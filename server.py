from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional, Literal
import uuid
from datetime import datetime, timezone


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI(title="LabShoes31 API")
api_router = APIRouter(prefix="/api")


# ---------- Models ----------
class StatusCheck(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StatusCheckCreate(BaseModel):
    client_name: str


FormuleType = Literal["quick_clean", "deep_clean", "ultimate_restore"]


class BookingCreate(BaseModel):
    prenom: str = Field(..., min_length=1, max_length=80)
    nom: str = Field(..., min_length=1, max_length=80)
    contact: str = Field(..., min_length=3, max_length=120)  # email ou téléphone
    formule: FormuleType
    modele_chaussures: str = Field(..., min_length=1, max_length=120)
    date_souhaitee: str = Field(..., min_length=1, max_length=40)
    message: Optional[str] = Field(default="", max_length=1000)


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


# ---------- Status routes ----------
@api_router.get("/")
async def root():
    return {"message": "LabShoes31 API", "status": "ok"}


@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_obj = StatusCheck(**input.model_dump())
    doc = status_obj.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    await db.status_checks.insert_one(doc)
    return status_obj


@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find({}, {"_id": 0}).to_list(1000)
    for check in status_checks:
        if isinstance(check['timestamp'], str):
            check['timestamp'] = datetime.fromisoformat(check['timestamp'])
    return status_checks


# ---------- Booking routes ----------
@api_router.post("/bookings", response_model=Booking)
async def create_booking(payload: BookingCreate):
    booking = Booking(**payload.model_dump())
    doc = booking.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.bookings.insert_one(doc)
    return booking


@api_router.get("/bookings", response_model=List[Booking])
async def list_bookings():
    rows = await db.bookings.find({}, {"_id": 0}).sort("created_at", -1).to_list(1000)
    for r in rows:
        if isinstance(r.get('created_at'), str):
            r['created_at'] = datetime.fromisoformat(r['created_at'])
    return rows


@api_router.get("/bookings/{booking_id}", response_model=Booking)
async def get_booking(booking_id: str):
    row = await db.bookings.find_one({"id": booking_id}, {"_id": 0})
    if not row:
        raise HTTPException(status_code=404, detail="Réservation introuvable")
    if isinstance(row.get('created_at'), str):
        row['created_at'] = datetime.fromisoformat(row['created_at'])
    return row


# ---------- Pricing / services info ----------
@api_router.get("/services")
async def get_services():
    return {
        "services": [
            {
                "id": "quick_clean",
                "name": "Quick Clean",
                "price": 10,
                "currency": "EUR",
                "duration": "24-48h",
                "description": "Nettoyage rapide et efficace : extérieur, lacets, semelles. Idéal pour un entretien régulier.",
                "features": [
                    "Dépoussiérage complet",
                    "Nettoyage extérieur doux",
                    "Lacets lavés",
                    "Semelles dégraissées"
                ]
            },
            {
                "id": "deep_clean",
                "name": "Deep Clean",
                "price": 15,
                "currency": "EUR",
                "duration": "48-72h",
                "description": "Nettoyage en profondeur pour sneakers encrassées. Le best-seller du lab.",
                "features": [
                    "Tout du Quick Clean",
                    "Traitement taches tenaces",
                    "Nettoyage intérieur",
                    "Désodorisation",
                    "Protection hydrofuge légère"
                ]
            },
            {
                "id": "ultimate_restore",
                "name": "Ultimate Restore",
                "price": 20,
                "currency": "EUR",
                "duration": "3-5 jours",
                "description": "Restauration complète pour redonner vie à vos pièces iconiques.",
                "features": [
                    "Tout du Deep Clean",
                    "Retouche peinture / coloration",
                    "Restauration midsole",
                    "Déjaunissement semelle",
                    "Protection premium longue durée"
                ]
            }
        ]
    }


# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
