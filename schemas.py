"""
Database Schemas for Luxury Car Showroom

Each Pydantic model represents a MongoDB collection (collection name = class name lowercased).
These are used by the built-in database helper and also exposed at /schema for tooling.
"""
from typing import List, Optional
from pydantic import BaseModel, Field, EmailStr
from datetime import datetime


class User(BaseModel):
    name: str = Field(..., description="Full name")
    email: EmailStr = Field(..., description="Email address")
    password_hash: str = Field(..., description="Hashed password")
    role: str = Field("user", description="Role: user or admin")
    phone: Optional[str] = Field(None, description="Phone number")
    avatar_url: Optional[str] = Field(None, description="Avatar image URL")
    is_active: bool = Field(True, description="Is the account active")


class Session(BaseModel):
    user_id: str = Field(..., description="User ID")
    token: str = Field(..., description="Session token")
    created_at: Optional[datetime] = None


class Car(BaseModel):
    brand: str
    model: str
    year: int
    price: float
    km: Optional[int] = Field(None, description="Kilometers driven")
    condition: str = Field("used", description="new or used")
    images: List[str] = Field(default_factory=list)
    description: Optional[str] = None
    featured: bool = False
    status: str = Field("available", description="available, sold, pending")


class SellSubmission(BaseModel):
    user_id: Optional[str] = None
    name: str
    email: EmailStr
    phone: Optional[str] = None
    car_details: str
    price: Optional[float] = None
    images: List[str] = Field(default_factory=list)
    status: str = Field("pending", description="pending, approved, rejected")


class Part(BaseModel):
    title: str
    brand: Optional[str] = None
    category: str
    price: float
    stock: int = 0
    images: List[str] = Field(default_factory=list)
    description: Optional[str] = None


class Order(BaseModel):
    user_id: str
    items: List[dict] = Field(..., description="Cart items with type and id")
    amount: float
    status: str = Field("processing")


class Wishlist(BaseModel):
    user_id: str
    item_type: str = Field(..., description="car or part")
    item_id: str


class Inquiry(BaseModel):
    name: str
    email: EmailStr
    phone: Optional[str] = None
    subject: Optional[str] = None
    message: str


class Message(BaseModel):
    user_id: Optional[str] = None
    subject: str
    content: str

