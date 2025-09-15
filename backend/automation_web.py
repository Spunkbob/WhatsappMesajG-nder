import sys, asyncio, urllib.parse, traceback, random
from pathlib import Path
from typing import List, Dict, Optional
from playwright.async_api import async_playwright, TimeoutError as PWTimeoutError, Page, BrowserContext

# Windows: Playwright için selector policy
if sys.platform.startswith("win"):
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception:
        pass

BASE_DIR = Path(__file__).parent
USER_DATA_DIR = BASE_DIR / "automation_profile"
USER_DATA_DIR.mkdir(exist_ok=True)

WHATSAPP_URL = "https://web.whatsapp.com"

def _normalize_phone(p: str) -> str:
    p = (p or "").strip().replace(" ", "").replace("-", "")
    if p.startswith("+"): p = p[1:]
    return "".join(ch for ch in p if ch.isdigit())

class WhatsAppWeb:
    """Tek sefer tarayıcı açar, aynı sayfayı tüm gönderimlerde tekrar kullanır."""
    def __init__(self):
        self._playwright = None
        self._ctx: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        self._channel_used = None
        # hız/ritim ayarları
        self.min_delay_ms = 900
        self.max_delay_ms = 1600
        self.cooldown_every = 15
        self.cooldown_ms = 4000
        self.long_cooldown_every = 50
        self.long_cooldown_ms = 9000

    async def _ensure_started(self):
        if self._ctx and self._page:
            return
        self._playwright = await async_playwright().start()
        last_err = None
        for channel, label in (("msedge","Edge"), ("chrome","Chrome"), (None,"Chromium")):
            try:
                self._ctx = await self._playwright.chromium.launch_persistent_context(
                    user_data_dir=str(USER_DATA_DIR),
                    headless=False,
                    channel=channel
                )
                self._channel_used = label
                self._page = await self._ctx.new_page()
                break
            except Exception as e:
                last_err = f"{label} açılış hatası: {repr(e)}"
                continue
        if not self._ctx or not self._page:
            raise RuntimeError(last_err or "Tarayıcı başlatılamadı")

    async def _handle_banners(self):
        """'Use here/Burada kullan' gibi uyarılara tıkla."""
        assert self._page
        try:
            btn = self._page.locator(
                "button:has-text('Use here'), button:has-text('Burada kullan'), div[role=button]:has-text('Use here'), div[role=button]:has-text('Burada kullan')"
            )
            if await btn.count() > 0:
                await btn.first.click()
        except Exception:
            pass

    async def _ensure_logged_in(self) -> str:
        assert self._page
        await self._page.goto(WHATSAPP_URL, wait_until="domcontentloaded")
        await self._handle_banners()
        try:
            await self._page.wait_for_selector("div[role=grid]", timeout=8000)
            return "ok"
        except PWTimeoutError:
            pass
        for sel in ("canvas", "img[alt*='QR']", "div[data-ref]"):
            try:
                await self._page.wait_for_selector(sel, timeout=6000)
                return "need_qr"
            except PWTimeoutError:
                continue
        try:
            await self._page.wait_for_selector("div[role=grid]", timeout=10000)
            return "ok"
        except PWTimeoutError:
            return "unknown"

    async def _find_composer(self):
        """Mesaj yazı alanını bul (farklı UI sürümlerine dayanıklı)."""
        assert self._page
        candidates = [
            'div[contenteditable="true"][data-tab]',
            'div[contenteditable="true"]',
            'div.role-composer [contenteditable="true"]',
        ]
        for sel in candidates:
            loc = self._page.locator(sel)
            try:
                await loc.first.wait_for(timeout=8000)
                return loc.first
            except Exception:
                continue
        raise PWTimeoutError("Yazı alanı bulunamadı")

    async def _click_send_button(self) -> bool:
        """Gönder düğmesine tıkla; true/false dön."""
        assert self._page
        send_selectors = [
            'button[aria-label*="Gönder"]',
            'button[aria-label*="Send"]',
            'button span[data-icon="send"]',
            'span[data-icon="send"]',
        ]
        for sel in send_selectors:
            el = self._page.locator(sel)
            try:
                if await el.count() > 0:
                    await el.first.click()
                    return True
            except Exception:
                continue
        return False

    async def _composer_text_empty(self, composer) -> bool:
        """Composer boş mu (innerText'e göre)?"""
        try:
            txt = await composer.evaluate("(n) => n.innerText || ''")
            return len((txt or "").strip()) == 0
        except Exception:
            return False

    async def _send_one(self, phone: str, message: str) -> Dict:
        assert self._page
        phone = _normalize_phone(phone)
        if not phone:
            return {"phone": phone, "status": "invalid", "error": "Geçersiz numara"}

        encoded = urllib.parse.quote(message, safe="")
        url = f"https://web.whatsapp.com/send?phone={phone}&text={encoded}"
        try:
            await self._page.goto(url, wait_until="load")
            await self._handle_banners()

            composer = await self._find_composer()
            await composer.click()

            # Bazı hesaplarda &text= içeriği gelmeyebiliyor; boşsa yaz.
            if await self._composer_text_empty(composer):
                await self._page.keyboard.type(message, delay=10)

            # Önce "Gönder" düğmesini tıklamayı dene (Enter ayarı farklı olabilir)
            clicked = await self._click_send_button()
            if not clicked:
                # olmazsa Enter -> Ctrl+Enter (farklı gönderim tercihleri için)
                try:
                    await self._page.keyboard.press("Enter")
                    await self._page.wait_for_timeout(300)
                except Exception:
                    pass
                # hâlâ emin değilsek bir de Ctrl+Enter
                try:
                    await self._page.keyboard.press("Control+Enter")
                    await self._page.wait_for_timeout(300)
                except Exception:
                    pass

            # ufak bekleme
            await self._page.wait_for_timeout(600)
            return {"phone": phone, "status": "sent"}
        except PWTimeoutError:
            return {"phone": phone, "status": "timeout", "error": "Sohbet/yazı alanı bulunamadı"}
        except Exception as e:
            return {"phone": phone, "status": "error", "error": repr(e)}

    async def send_many(self, numbers: List[str], message: str) -> Dict:
        if not numbers:
            return {"status": "no_recipients"}

        await self._ensure_started()
        state = await self._ensure_logged_in()
        if state == "need_qr":
            return {"status": "need_qr", "info": "Lütfen açılan WhatsApp Web penceresinde QR kodunu okutun.", "channel": self._channel_used}
        if state == "unknown":
            return {"status": "error", "error": "WhatsApp Web yüklenemedi.", "channel": self._channel_used}

        results = []
        for i, raw in enumerate(numbers, start=1):
            res = await self._send_one(raw, message)
            results.append(res)

            # hız sınırlaması + küçük varyasyon
            d = random.randint(self.min_delay_ms, self.max_delay_ms)
            await self._page.wait_for_timeout(d)
            if self.cooldown_every and (i % self.cooldown_every == 0):
                await self._page.wait_for_timeout(self.cooldown_ms)
            if self.long_cooldown_every and (i % self.long_cooldown_every == 0):
                await self._page.wait_for_timeout(self.long_cooldown_ms)

        ok_count = sum(1 for r in results if r.get("status") == "sent")
        return {"status": "ok", "channel": self._channel_used, "sent": ok_count, "total": len(numbers), "results": results}

    async def close(self):
        try:
            if self._ctx:
                await self._ctx.close()
        except Exception:
            pass
        try:
            if self._playwright:
                await self._playwright.stop()
        except Exception:
            pass
        self._ctx = None
        self._page = None
        self._playwright = None

# Tek global instance
_whats = WhatsAppWeb()

async def send_via_whatsapp_web(numbers: List[str], message: str) -> Dict:
    return await _whats.send_many(numbers, message)

async def diagnose_launch() -> Dict:
    info = []
    try:
        await _whats._ensure_started()
        state = await _whats._ensure_logged_in()
        return {"ok": True, "channel": _whats._channel_used, "state": state}
    except Exception as e:
        info.append({"error": repr(e), "traceback": traceback.format_exc()})
        return {"ok": False, "tried": info}