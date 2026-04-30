import os
import uuid
import logging
from pathlib import Path
from typing import List, Optional, Literal
from datetime import datetime, timezone

from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient


# ---------- ENV ----------
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

MONGO_URL = os.environ.get("MONGO_URL")
DB_NAME = os.environ.get("DB_NAME")


if not MONGO_URL or not DB_NAME:
    raise Exception("❌ Variables .env manquantes (MONGO_URL / DB_NAME)")


client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]


# ---------- APP ----------
app = FastAPI(title="LabShoes31 API")
api_router = APIRouter(prefix="/api")


# ---------- MODELS ----------
class StatusCheck(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StatusCheckCreate(BaseModel):
    client_name: str


FormuleType = Literal["quick_clean", "deep_clean", "ultimate_restore"]


class BookingCreate(BaseModel):
    prenom: str
    nom: str
    contact: str
    formule: FormuleType
    modele_chaussures: str
    date_souhaitee: str
    message: Optional[str] = ""


class Booking(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    prenom: str
    nom: str
    contact: str
    formule: FormuleType
    modele_chaussures: str
    date_souhaitee: str
    message: str = ""
    status: str = "pending"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ---------- ROUTES ----------
@api_router.get("/")
async def root():
    return {"message": "LabShoes31 API", "status": "ok"}


@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    obj = StatusCheck(**input.model_dump())
    doc = obj.model_dump()
    doc["timestamp"] = doc["timestamp"].isoformat()
    await db.status_checks.insert_one(doc)
    return obj


@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    data = await db.status_checks.find({}, {"_id": 0}).to_list(1000)
    return data


@api_router.post("/bookings", response_model=Booking)
async def create_booking(payload: BookingCreate):
    booking = Booking(**payload.model_dump())
    doc = booking.model_dump()
    doc["created_at"] = doc["created_at"].isoformat()
    await db.bookings.insert_one(doc)
    return booking


@api_router.get("/bookings", response_model=List[Booking])
async def list_bookings():
    return await db.bookings.find({}, {"_id": 0}).to_list(1000)


@api_router.get("/bookings/{booking_id}", response_model=Booking)
async def get_booking(booking_id: str):
    row = await db.bookings.find_one({"id": booking_id}, {"_id": 0})
    if not row:
        raise HTTPException(status_code=404, detail="Réservation introuvable")
    return row


# ---------- SERVICES ----------
@api_router.get("/services")
async def get_services():
    return {
        "services": [
            {"id": "quick_clean", "price": 10},
            {"id": "deep_clean", "price": 15},
            {"id": "ultimate_restore", "price": 20}
        ]
    }


# ---------- APP ----------
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown():
    client.close()
