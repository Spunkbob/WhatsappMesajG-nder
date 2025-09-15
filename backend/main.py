# -*- coding: utf-8 -*-
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import json
from pathlib import Path
import uuid
import re

from automation_web import send_via_whatsapp_web

DATA_FILE = Path("people.json")
app = FastAPI(title="WhatsApp Bulk Sender")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class Person(BaseModel):
    id: str
    name: str
    phone: str
    note: Optional[str] = ""

class PersonCreate(BaseModel):
    name: str
    phone: str
    note: Optional[str] = ""

class PersonUpdate(BaseModel):
    name: str
    phone: str
    note: Optional[str] = ""

class SendRequest(BaseModel):
    ids: List[str]
    message: str

def load_people() -> List[Person]:
    if not DATA_FILE.exists():
        return []
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            raw = json.load(f)
        people: List[Person] = []
        for p in raw:
            people.append(
                Person(
                    id=p.get("id") or uuid.uuid4().hex,
                    name=p.get("name", ""),
                    phone=re.sub(r"\D", "", str(p.get("phone", ""))),
                    note=p.get("note") or "",
                )
            )
        return people
    except Exception:
        return []

def save_people(people: List[Person]) -> None:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump([p.dict() for p in people], f, ensure_ascii=False, indent=2)

@app.get("/ping")
def ping():
    return {"ok": True}

@app.get("/people")
def get_people():
    return load_people()

@app.post("/people")
def add_person(payload: PersonCreate):
    people = load_people()
    newp = Person(
        id=uuid.uuid4().hex,
        name=payload.name.strip(),
        phone=re.sub(r"\D", "", payload.phone),
        note=(payload.note or "").strip(),
    )
    people.append(newp)
    save_people(people)
    return newp

@app.put("/people/{person_id}")
def update_person(person_id: str, payload: PersonUpdate):
    people = load_people()
    for i, person in enumerate(people):
        if person.id == person_id:
            people[i] = Person(
                id=person_id,
                name=payload.name.strip(),
                phone=re.sub(r"\D", "", payload.phone),
                note=(payload.note or "").strip(),
            )
            save_people(people)
            return people[i]
    raise HTTPException(status_code=404, detail="Kişi bulunamadı")

@app.delete("/people/{person_id}")
def delete_person(person_id: str):
    people = load_people()
    new_people = [p for p in people if p.id != person_id]
    if len(people) == len(new_people):
        raise HTTPException(status_code=404, detail="Kişi bulunamadı")
    save_people(new_people)
    return {"ok": True}

@app.post("/send_web")
async def send_web(req: SendRequest):
    try:
        people = load_people()
        id_to_phone = {p.id: p.phone for p in people}
        numbers = [id_to_phone[i] for i in req.ids if id_to_phone.get(i)]
        if not numbers:
            return {"status": "no_recipients"}
        result = await send_via_whatsapp_web(numbers, req.message)
        return result
    except Exception as e:
        import traceback
        return {
            "status": "error",
            "error": repr(e),
            "traceback": traceback.format_exc(),
            "retryable": True  # frontend’e: “tekrar dene” sinyali
        }