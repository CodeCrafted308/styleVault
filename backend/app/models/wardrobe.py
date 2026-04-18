from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from bson import ObjectId
from .user import PyObjectId

class ClothingCategory(str, Enum):
    TOP = "top"
    BOTTOM = "bottom"
    DRESS = "dress"
    OUTERWEAR = "outerwear"
    SHOES = "shoes"
    ACCESSORY = "accessory"

class Occasion(str, Enum):
    CASUAL = "casual"
    BUSINESS = "business"
    FORMAL = "formal"
    SPORTS = "sports"
    PARTY = "party"
    DATE = "date"

class Fabric(str, Enum):
    COTTON = "cotton"
    WOOL = "wool"
    SILK = "silk"
    DENIM = "denim"
    LEATHER = "leather"
    SYNTHETIC = "synthetic"

class ColorPalette(str, Enum):
    NEUTRAL = "neutral"
    WARM = "warm"
    COOL = "cool"
    MONOCHROME = "monochrome"
    VIBRANT = "vibrant"

class WardrobeItemBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    category: ClothingCategory
    brand: Optional[str] = Field(None, max_length=50)
    color: str = Field(..., max_length=30)
    occasion: List[Occasion] = Field(default_factory=list)
    fabric: Fabric
    size: Optional[str] = Field(None, max_length=10)
    image_url: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    color_palette: ColorPalette = ColorPalette.NEUTRAL
    style_vector: Optional[List[float]] = Field(default_factory=list)  # For AI recommendations

class WardrobeItemCreate(WardrobeItemBase):
    user_id: PyObjectId

class WardrobeItemUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    category: Optional[ClothingCategory] = None
    brand: Optional[str] = Field(None, max_length=50)
    color: Optional[str] = Field(None, max_length=30)
    occasion: Optional[List[Occasion]] = None
    fabric: Optional[Fabric] = None
    size: Optional[str] = Field(None, max_length=10)
    image_url: Optional[str] = None
    tags: Optional[List[str]] = None
    color_palette: Optional[ColorPalette] = None

class WardrobeItem(WardrobeItemBase):
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    user_id: PyObjectId
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True

class OutfitBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    occasion: Occasion
    items: List[PyObjectId] = Field(default_factory=list)

class OutfitCreate(OutfitBase):
    user_id: PyObjectId

class OutfitUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    occasion: Optional[Occasion] = None
    items: Optional[List[PyObjectId]] = None

class Outfit(OutfitBase):
    id: PyObjectId = Field(default_factory=PyObjectId, alias="_id")
    user_id: PyObjectId
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    compatibility_score: Optional[float] = Field(None, ge=0, le=100)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True

class RecommendationRequest(BaseModel):
    base_item_id: PyObjectId
    user_id: PyObjectId
    max_recommendations: int = Field(default=3, ge=1, le=10)

class RecommendationResponse(BaseModel):
    recommended_items: List[WardrobeItem]
    compatibility_scores: List[float]
    base_item: WardrobeItem
