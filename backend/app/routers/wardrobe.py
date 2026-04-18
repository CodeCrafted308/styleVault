from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Optional
from bson import ObjectId

from ..models.wardrobe import (
    WardrobeItem, WardrobeItemCreate, WardrobeItemUpdate,
    ClothingCategory, Occasion, Fabric, ColorPalette
)
from ..models.user import User
from ..auth.security import get_current_active_user, can_access_client_wardrobe
from ..database import get_database
from ..services.recommendation_engine import RecommendationEngine
from ..auth.rbac import check_permission, Permission

router = APIRouter(prefix="/wardrobe", tags=["wardrobe"])
recommendation_engine = RecommendationEngine()

@router.post("/", response_model=WardrobeItem)
async def create_wardrobe_item(
    item: WardrobeItemCreate,
    current_user: User = Depends(get_current_active_user)
):
    """Add a new item to wardrobe"""
    # Check permissions
    if not check_permission(current_user.role, Permission.CREATE_OWN_WARDROBE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    db = await get_database()
    
    # Generate style vector for AI recommendations
    item_dict = item.dict()
    item_dict["style_vector"] = await recommendation_engine.generate_style_vector(
        WardrobeItem(**item_dict)
    )
    
    result = await db.wardrobes.insert_one(item_dict)
    created_item = await db.wardrobes.find_one({"_id": result.inserted_id})
    
    return WardrobeItem(**created_item)

@router.get("/", response_model=List[WardrobeItem])
async def get_wardrobe_items(
    client_id: Optional[str] = Query(None),
    category: Optional[ClothingCategory] = Query(None),
    occasion: Optional[Occasion] = Query(None),
    color_palette: Optional[ColorPalette] = Query(None),
    current_user: User = Depends(get_current_active_user)
):
    """Get wardrobe items with optional filters"""
    db = await get_database()
    
    # Determine which user's wardrobe to access
    target_user_id = str(current_user.id)
    if client_id:
        # Stylist accessing client's wardrobe
        await can_access_client_wardrobe(client_id, current_user)
        target_user_id = client_id
    
    # Build query
    query = {"user_id": target_user_id}
    
    if category:
        query["category"] = category
    if occasion:
        query["occasion"] = occasion
    if color_palette:
        query["color_palette"] = color_palette
    
    # Execute query
    cursor = db.wardrobes.find(query)
    items = []
    
    async for item_doc in cursor:
        items.append(WardrobeItem(**item_doc))
    
    return items

@router.get("/{item_id}", response_model=WardrobeItem)
async def get_wardrobe_item(
    item_id: str,
    client_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user)
):
    """Get a specific wardrobe item"""
    db = await get_database()
    
    # Determine which user's wardrobe to access
    target_user_id = str(current_user.id)
    if client_id:
        await can_access_client_wardrobe(client_id, current_user)
        target_user_id = client_id
    
    item = await db.wardrobes.find_one({
        "_id": ObjectId(item_id),
        "user_id": target_user_id
    })
    
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wardrobe item not found"
        )
    
    return WardrobeItem(**item)

@router.put("/{item_id}", response_model=WardrobeItem)
async def update_wardrobe_item(
    item_id: str,
    item_update: WardrobeItemUpdate,
    client_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user)
):
    """Update a wardrobe item"""
    db = await get_database()
    
    # Determine which user's wardrobe to access
    target_user_id = str(current_user.id)
    if client_id:
        await can_access_client_wardrobe(client_id, current_user)
        target_user_id = client_id
    
    # Check permissions
    if client_id:
        permission = Permission.UPDATE_CLIENT_WARDROBE
    else:
        permission = Permission.UPDATE_OWN_WARDROBE
    
    if not check_permission(current_user.role, permission):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    # Check if item exists
    existing_item = await db.wardrobes.find_one({
        "_id": ObjectId(item_id),
        "user_id": target_user_id
    })
    
    if not existing_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wardrobe item not found"
        )
    
    # Update item
    update_data = item_update.dict(exclude_unset=True)
    update_data["updated_at"] = ObjectId().generation_time
    
    await db.wardrobes.update_one(
        {"_id": ObjectId(item_id)},
        {"$set": update_data}
    )
    
    updated_item = await db.wardrobes.find_one({"_id": ObjectId(item_id)})
    return WardrobeItem(**updated_item)

@router.delete("/{item_id}")
async def delete_wardrobe_item(
    item_id: str,
    client_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user)
):
    """Delete a wardrobe item"""
    db = await get_database()
    
    # Determine which user's wardrobe to access
    target_user_id = str(current_user.id)
    if client_id:
        await can_access_client_wardrobe(client_id, current_user)
        target_user_id = client_id
    
    # Check permissions
    if client_id:
        permission = Permission.DELETE_OWN_WARDROBE  # Stylists can delete client items
    else:
        permission = Permission.DELETE_OWN_WARDROBE
    
    if not check_permission(current_user.role, permission):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    # Delete item
    result = await db.wardrobes.delete_one({
        "_id": ObjectId(item_id),
        "user_id": target_user_id
    })
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wardrobe item not found"
        )
    
    return {"message": "Item deleted successfully"}

@router.get("/categories/list", response_model=List[str])
async def get_categories():
    """Get all available clothing categories"""
    return [category.value for category in ClothingCategory]

@router.get("/occasions/list", response_model=List[str])
async def get_occasions():
    """Get all available occasions"""
    return [occasion.value for occasion in Occasion]

@router.get("/fabrics/list", response_model=List[str])
async def get_fabrics():
    """Get all available fabric types"""
    return [fabric.value for fabric in Fabric]

@router.get("/color-palettes/list", response_model=List[str])
async def get_color_palettes():
    """Get all available color palettes"""
    return [palette.value for palette in ColorPalette]
