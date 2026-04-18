from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Optional
from bson import ObjectId

from ..models.wardrobe import Outfit, OutfitCreate, OutfitUpdate
from ..models.user import User
from ..auth.security import get_current_active_user, can_access_client_wardrobe
from ..database import get_database
from ..services.recommendation_engine import RecommendationEngine
from ..auth.rbac import check_permission, Permission

router = APIRouter(prefix="/outfits", tags=["outfits"])
recommendation_engine = RecommendationEngine()

@router.post("/", response_model=Outfit)
async def create_outfit(
    outfit: OutfitCreate,
    current_user: User = Depends(get_current_active_user)
):
    """Create a new outfit"""
    # Check permissions
    if not check_permission(current_user.role, Permission.CREATE_OWN_OUTFITS):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    db = await get_database()
    
    # Verify all items belong to the user
    item_ids = [str(item_id) for item_id in outfit.items]
    items_count = await db.wardrobes.count_documents({
        "_id": {"$in": item_ids},
        "user_id": str(outfit.user_id)
    })
    
    if items_count != len(item_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Some items do not belong to the user or do not exist"
        )
    
    # Calculate compatibility score
    if len(outfit.items) > 1:
        items_cursor = db.wardrobes.find({"_id": {"$in": item_ids}})
        items = []
        async for item_doc in items_cursor:
            items.append(item_doc)
        
        # Calculate average compatibility
        total_score = 0
        comparisons = 0
        for i, item1 in enumerate(items):
            for j, item2 in enumerate(items):
                if i < j:  # Avoid duplicate comparisons
                    from ..models.wardrobe import WardrobeItem
                    wardrobe_item1 = WardrobeItem(**item1)
                    wardrobe_item2 = WardrobeItem(**item2)
                    score = await recommendation_engine._calculate_compatibility_score(
                        wardrobe_item1, wardrobe_item2
                    )
                    total_score += score
                    comparisons += 1
        
        avg_score = total_score / comparisons if comparisons > 0 else 50
    else:
        avg_score = 50
    
    # Create outfit
    outfit_dict = outfit.dict()
    outfit_dict["compatibility_score"] = avg_score
    
    result = await db.outfits.insert_one(outfit_dict)
    created_outfit = await db.outfits.find_one({"_id": result.inserted_id})
    
    return Outfit(**created_outfit)

@router.get("/", response_model=List[Outfit])
async def get_outfits(
    client_id: Optional[str] = None,
    current_user: User = Depends(get_current_active_user)
):
    """Get all outfits for a user"""
    db = await get_database()
    
    # Determine which user's outfits to access
    target_user_id = str(current_user.id)
    if client_id:
        await can_access_client_wardrobe(client_id, current_user)
        target_user_id = client_id
    
    cursor = db.outfits.find({"user_id": target_user_id})
    outfits = []
    
    async for outfit_doc in cursor:
        outfits.append(Outfit(**outfit_doc))
    
    return outfits

@router.get("/{outfit_id}", response_model=Outfit)
async def get_outfit(
    outfit_id: str,
    client_id: Optional[str] = None,
    current_user: User = Depends(get_current_active_user)
):
    """Get a specific outfit"""
    db = await get_database()
    
    # Determine which user's outfits to access
    target_user_id = str(current_user.id)
    if client_id:
        await can_access_client_wardrobe(client_id, current_user)
        target_user_id = client_id
    
    outfit = await db.outfits.find_one({
        "_id": ObjectId(outfit_id),
        "user_id": target_user_id
    })
    
    if not outfit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Outfit not found"
        )
    
    return Outfit(**outfit)

@router.put("/{outfit_id}", response_model=Outfit)
async def update_outfit(
    outfit_id: str,
    outfit_update: OutfitUpdate,
    client_id: Optional[str] = None,
    current_user: User = Depends(get_current_active_user)
):
    """Update an outfit"""
    db = await get_database()
    
    # Determine which user's outfits to access
    target_user_id = str(current_user.id)
    if client_id:
        await can_access_client_wardrobe(client_id, current_user)
        target_user_id = client_id
    
    # Check permissions
    if not check_permission(current_user.role, Permission.UPDATE_OWN_OUTFITS):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    # Check if outfit exists
    existing_outfit = await db.outfits.find_one({
        "_id": ObjectId(outfit_id),
        "user_id": target_user_id
    })
    
    if not existing_outfit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Outfit not found"
        )
    
    # Update outfit
    update_data = outfit_update.dict(exclude_unset=True)
    update_data["updated_at"] = ObjectId().generation_time
    
    # Recalculate compatibility score if items changed
    if "items" in update_data:
        item_ids = [str(item_id) for item_id in update_data["items"]]
        items_cursor = db.wardrobes.find({"_id": {"$in": item_ids}})
        items = []
        async for item_doc in items_cursor:
            items.append(item_doc)
        
        if len(items) > 1:
            total_score = 0
            comparisons = 0
            for i, item1 in enumerate(items):
                for j, item2 in enumerate(items):
                    if i < j:
                        from ..models.wardrobe import WardrobeItem
                        wardrobe_item1 = WardrobeItem(**item1)
                        wardrobe_item2 = WardrobeItem(**item2)
                        score = await recommendation_engine._calculate_compatibility_score(
                            wardrobe_item1, wardrobe_item2
                        )
                        total_score += score
                        comparisons += 1
            
            avg_score = total_score / comparisons if comparisons > 0 else 50
            update_data["compatibility_score"] = avg_score
    
    await db.outfits.update_one(
        {"_id": ObjectId(outfit_id)},
        {"$set": update_data}
    )
    
    updated_outfit = await db.outfits.find_one({"_id": ObjectId(outfit_id)})
    return Outfit(**updated_outfit)

@router.delete("/{outfit_id}")
async def delete_outfit(
    outfit_id: str,
    client_id: Optional[str] = None,
    current_user: User = Depends(get_current_active_user)
):
    """Delete an outfit"""
    db = await get_database()
    
    # Determine which user's outfits to access
    target_user_id = str(current_user.id)
    if client_id:
        await can_access_client_wardrobe(client_id, current_user)
        target_user_id = client_id
    
    # Check permissions
    if not check_permission(current_user.role, Permission.DELETE_OWN_OUTFITS):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    # Delete outfit
    result = await db.outfits.delete_one({
        "_id": ObjectId(outfit_id),
        "user_id": target_user_id
    })
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Outfit not found"
        )
    
    return {"message": "Outfit deleted successfully"}
