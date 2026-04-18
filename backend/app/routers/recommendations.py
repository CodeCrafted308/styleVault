from fastapi import APIRouter, Depends, HTTPException, status
from typing import List

from ..models.wardrobe import RecommendationRequest, RecommendationResponse
from ..models.user import User
from ..auth.security import get_current_active_user, can_access_client_wardrobe
from ..services.recommendation_engine import RecommendationEngine

router = APIRouter(prefix="/recommendations", tags=["recommendations"])
recommendation_engine = RecommendationEngine()

@router.post("/", response_model=RecommendationResponse)
async def get_recommendations(
    request: RecommendationRequest,
    current_user: User = Depends(get_current_active_user)
):
    """Get AI-powered outfit recommendations based on a base item"""
    # Check if user can access the requested wardrobe
    user_id = str(request.user_id)
    if user_id != str(current_user.id):
        await can_access_client_wardrobe(user_id, current_user)
    
    # Get recommendations
    recommended_items, compatibility_scores = await recommendation_engine.get_recommendations(
        base_item_id=str(request.base_item_id),
        user_id=user_id,
        max_recommendations=request.max_recommendations
    )
    
    if not recommended_items:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No recommendations found or base item not found"
        )
    
    # Get base item for response
    from ..database import get_database
    db = await get_database()
    base_item_doc = await db.wardrobes.find_one({
        "_id": str(request.base_item_id),
        "user_id": user_id
    })
    
    if not base_item_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Base item not found"
        )
    
    from ..models.wardrobe import WardrobeItem
    base_item = WardrobeItem(**base_item_doc)
    
    return RecommendationResponse(
        recommended_items=recommended_items,
        compatibility_scores=compatibility_scores,
        base_item=base_item
    )

@router.get("/style-analysis/{item_id}")
async def get_style_analysis(
    item_id: str,
    client_id: str = None,
    current_user: User = Depends(get_current_active_user)
):
    """Get detailed style analysis for a specific item"""
    from ..database import get_database
    db = await get_database()
    
    # Determine which user's wardrobe to access
    target_user_id = str(current_user.id)
    if client_id:
        await can_access_client_wardrobe(client_id, current_user)
        target_user_id = client_id
    
    # Get item
    item_doc = await db.wardrobes.find_one({
        "_id": item_id,
        "user_id": target_user_id
    })
    
    if not item_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Item not found"
        )
    
    from ..models.wardrobe import WardrobeItem
    item = WardrobeItem(**item_doc)
    
    # Generate style analysis
    analysis = {
        "item_id": item_id,
        "style_vector": item.style_vector,
        "color_analysis": {
            "primary_color": item.color,
            "color_palette": item.color_palette.value,
            "versatility_score": await recommendation_engine._calculate_color_compatibility(item, item)
        },
        "occasion_suitability": [
            {
                "occasion": occ.value,
                "suitability": 0.9 if occ in item.occasion else 0.3
            }
            for occ in item.occasion
        ],
        "style_tags": item.tags,
        "compatibility_potential": 0.8  # Placeholder for more complex analysis
    }
    
    return analysis
