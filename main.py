import os
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from datetime import datetime, timedelta
import hashlib
import secrets

from database import db, create_document, get_documents
from schemas import User, Car, Part, Wishlist, Inquiry, SellSubmission, Session, Order, Message

app = FastAPI(title="Luxury Car Showroom API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Utilities

def hash_password(password: str) -> str:
    salt = os.getenv("AUTH_SALT", "static_salt")
    return hashlib.sha256((salt + password).encode()).hexdigest()


def create_token() -> str:
    return secrets.token_hex(32)


class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class CarCreateRequest(BaseModel):
    brand: str
    model: str
    year: int
    price: float
    km: Optional[int] = None
    condition: str = "used"
    images: List[str] = []
    description: Optional[str] = None
    featured: bool = False
    status: str = "available"


class PartCreateRequest(BaseModel):
    title: str
    brand: Optional[str] = None
    category: str
    price: float
    stock: int = 0
    images: List[str] = []
    description: Optional[str] = None


class WishlistRequest(BaseModel):
    user_id: str
    item_type: str
    item_id: str


class InquiryRequest(BaseModel):
    name: str
    email: EmailStr
    phone: Optional[str] = None
    subject: Optional[str] = None
    message: str


class SellRequest(BaseModel):
    name: str
    email: EmailStr
    phone: Optional[str] = None
    car_details: str
    price: Optional[float] = None
    images: List[str] = []


# Auth endpoints
@app.post("/api/auth/register")
def register(req: RegisterRequest):
    if db["user"].find_one({"email": req.email}):
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        name=req.name,
        email=req.email,
        password_hash=hash_password(req.password),
        role="user",
    )
    user_id = create_document("user", user)
    token = create_token()
    create_document("session", Session(user_id=user_id, token=token))
    return {"user_id": user_id, "token": token}


@app.post("/api/auth/login")
def login(req: LoginRequest):
    user = db["user"].find_one({"email": req.email})
    if not user or user.get("password_hash") != hash_password(req.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_token()
    create_document("session", Session(user_id=str(user["_id"]), token=token))
    return {"user_id": str(user["_id"]), "token": token, "role": user.get("role", "user")}


# Cars
@app.get("/api/cars")
def list_cars(
    brand: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    model: Optional[str] = None,
    km: Optional[int] = Query(None, description="Max kilometers"),
    condition: Optional[str] = None,
    featured: Optional[bool] = None,
    limit: int = 50,
):
    f = {}
    if brand: f["brand"] = {"$regex": brand, "$options": "i"}
    if model: f["model"] = {"$regex": model, "$options": "i"}
    if condition: f["condition"] = condition
    if km is not None: f["km"] = {"$lte": km}
    if featured is not None: f["featured"] = featured
    price_filter = {}
    if min_price is not None: price_filter["$gte"] = min_price
    if max_price is not None: price_filter["$lte"] = max_price
    if price_filter: f["price"] = price_filter

    cars = get_documents("car", f, limit)
    # Convert ObjectId to string
    for c in cars:
        c["id"] = str(c.pop("_id"))
    return {"items": cars}


@app.post("/api/cars")
def create_car(car: CarCreateRequest):
    car_id = create_document("car", Car(**car.model_dump()))
    return {"id": car_id}


# Parts
@app.get("/api/parts")
def list_parts(
    q: Optional[str] = None,
    category: Optional[str] = None,
    brand: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    limit: int = 50,
):
    f = {}
    if q: f["title"] = {"$regex": q, "$options": "i"}
    if category: f["category"] = category
    if brand: f["brand"] = brand
    price_filter = {}
    if min_price is not None: price_filter["$gte"] = min_price
    if max_price is not None: price_filter["$lte"] = max_price
    if price_filter: f["price"] = price_filter

    parts = get_documents("part", f, limit)
    for p in parts:
        p["id"] = str(p.pop("_id"))
    return {"items": parts}


@app.post("/api/parts")
def create_part(part: PartCreateRequest):
    part_id = create_document("part", Part(**part.model_dump()))
    return {"id": part_id}


# Wishlist
@app.post("/api/wishlist")
def add_wishlist(item: WishlistRequest):
    wid = create_document("wishlist", Wishlist(**item.model_dump()))
    return {"id": wid}


@app.get("/api/wishlist")
def get_wishlist(user_id: str):
    items = get_documents("wishlist", {"user_id": user_id})
    for it in items:
        it["id"] = str(it.pop("_id"))
    return {"items": items}


# Inquiries & Sell Submissions
@app.post("/api/inquiries")
def create_inquiry(req: InquiryRequest):
    iid = create_document("inquiry", Inquiry(**req.model_dump()))
    return {"id": iid}


@app.post("/api/sell")
def sell_submission(req: SellRequest):
    sid = create_document("sellsubmission", SellSubmission(**req.model_dump()))
    return {"id": sid}


# Basic dashboard data
@app.get("/api/stats")
def stats():
    cars_count = db["car"].count_documents({}) if db else 0
    parts_count = db["part"].count_documents({}) if db else 0
    sold_count = db["order"].count_documents({"status": "completed"}) if db else 0
    customers = db["user"].count_documents({}) if db else 0
    return {
        "cars_sold": sold_count,
        "happy_customers": max(customers, sold_count),
        "parts_in_stock": parts_count,
        "total_cars": cars_count,
    }


# Schema endpoint for tooling
@app.get("/schema")
def get_schema_definitions():
    from inspect import getmembers, isclass
    import schemas as schemas_module
    out = {}
    for name, obj in getmembers(schemas_module):
        if isclass(obj) and issubclass(obj, BaseModel) and name not in {"BaseModel"}:
            out[name] = obj.model_json_schema()
    return out


@app.get("/")
def read_root():
    return {"message": "Luxury Car Showroom API is running"}


@app.get("/test")
def test_database():
    response = {
        "backend": "✅ Running",
        "database": "❌ Not Available",
        "database_url": None,
        "database_name": None,
        "connection_status": "Not Connected",
        "collections": []
    }

    try:
        if db is not None:
            response["database"] = "✅ Available"
            response["database_url"] = "✅ Set" if os.getenv("DATABASE_URL") else "❌ Not Set"
            response["database_name"] = os.getenv("DATABASE_NAME") or "❌ Not Set"
            response["connection_status"] = "Connected"
            try:
                collections = db.list_collection_names()
                response["collections"] = collections[:10]
                response["database"] = "✅ Connected & Working"
            except Exception as e:
                response["database"] = f"⚠️  Connected but Error: {str(e)[:50]}"
        else:
            response["database"] = "⚠️  Available but not initialized"
    except Exception as e:
        response["database"] = f"❌ Error: {str(e)[:50]}"

    return response


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
