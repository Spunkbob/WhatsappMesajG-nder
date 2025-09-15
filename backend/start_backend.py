# -*- coding: utf-8 -*-
import sys, asyncio, uvicorn

if sys.platform.startswith("win"):
    try:
        # DOĞRU POLICY
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception:
        pass

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="debug",
    )