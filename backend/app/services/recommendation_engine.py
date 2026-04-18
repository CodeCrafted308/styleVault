import numpy as np
from typing import List, Dict, Any, Optional
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.feature_extraction.text import TfidfVectorizer
from ..models.wardrobe import WardrobeItem, ClothingCategory, Occasion, Fabric, ColorPalette
from ..database import get_database
import logging

logger = logging.getLogger(__name__)

class RecommendationEngine:
    def __init__(self):
        self.vectorizer = TfidfVectorizer(max_features=100, stop_words='english')
        self.style_weights = {
            'color_compatibility': 0.3,
            'occasion_match': 0.25,
            'fabric_harmony': 0.2,
            'category_complement': 0.15,
            'style_vector': 0.1
        }

    def _create_feature_vector(self, item: WardrobeItem) -> np.ndarray:
        """Create a comprehensive feature vector for a wardrobe item"""
        features = []
        
        # Color features (one-hot encoded)
        color_features = self._encode_color(item.color, item.color_palette)
        features.extend(color_features)
        
        # Category features (one-hot encoded)
        category_features = self._encode_category(item.category)
        features.extend(category_features)
        
        # Occasion features (multi-hot encoded)
        occasion_features = self._encode_occasions(item.occasion)
        features.extend(occasion_features)
        
        # Fabric features (one-hot encoded)
        fabric_features = self._encode_fabric(item.fabric)
        features.extend(fabric_features)
        
        # Style vector (if available)
        if item.style_vector:
            features.extend(item.style_vector[:10])  # Limit to first 10 dimensions
        else:
            features.extend([0.0] * 10)
        
        return np.array(features)

    def _encode_color(self, color: str, palette: ColorPalette) -> List[float]:
        """Encode color and palette information"""
        # Simple color encoding based on common color groups
        color_groups = {
            'neutral': ['black', 'white', 'gray', 'beige', 'tan', 'brown'],
            'warm': ['red', 'orange', 'yellow', 'pink', 'coral'],
            'cool': ['blue', 'green', 'purple', 'navy', 'teal'],
            'vibrant': ['neon', 'bright', 'bold', 'electric']
        }
        
        color_vec = [0.0] * 4  # 4 color groups
        color_lower = color.lower()
        
        for group, colors in color_groups.items():
            if any(c in color_lower for c in colors):
                color_vec[list(color_groups.keys()).index(group)] = 1.0
        
        # Add palette encoding
        palette_vec = [0.0] * 5  # 5 palette types
        palette_vec[list(ColorPalette).index(palette)] = 1.0
        
        return color_vec + palette_vec

    def _encode_category(self, category: ClothingCategory) -> List[float]:
        """One-hot encode clothing category"""
        categories = list(ClothingCategory)
        vec = [0.0] * len(categories)
        vec[categories.index(category)] = 1.0
        return vec

    def _encode_occasions(self, occasions: List[Occasion]) -> List[float]:
        """Multi-hot encode occasions"""
        occasion_list = list(Occasion)
        vec = [0.0] * len(occasion_list)
        for occasion in occasions:
            vec[occasion_list.index(occasion)] = 1.0
        return vec

    def _encode_fabric(self, fabric: Fabric) -> List[float]:
        """One-hot encode fabric type"""
        fabrics = list(Fabric)
        vec = [0.0] * len(fabrics)
        vec[fabrics.index(fabric)] = 1.0
        return vec

    def _calculate_color_compatibility(self, item1: WardrobeItem, item2: WardrobeItem) -> float:
        """Calculate color compatibility between two items"""
        # Basic color theory rules
        complementary_colors = {
            'blue': ['orange', 'yellow'],
            'red': ['green', 'blue'],
            'green': ['red', 'purple'],
            'yellow': ['purple', 'blue'],
            'purple': ['yellow', 'green'],
            'orange': ['blue', 'green']
        }
        
        color1 = item1.color.lower()
        color2 = item2.color.lower()
        
        # Same palette is always compatible
        if item1.color_palette == item2.color_palette:
            return 0.9
        
        # Check for complementary colors
        for base, complements in complementary_colors.items():
            if base in color1 and any(c in color2 for c in complements):
                return 0.8
            if base in color2 and any(c in color1 for c in complements):
                return 0.8
        
        # Neutral colors go with everything
        if item1.color_palette == ColorPalette.NEUTRAL or item2.color_palette == ColorPalette.NEUTRAL:
            return 0.7
        
        return 0.3

    def _calculate_occasion_match(self, item1: WardrobeItem, item2: WardrobeItem) -> float:
        """Calculate occasion compatibility"""
        common_occasions = set(item1.occasion) & set(item2.occasion)
        if not common_occasions:
            return 0.1
        
        # More common occasions = better match
        return len(common_occasions) / max(len(item1.occasion), len(item2.occasion))

    def _calculate_fabric_harmony(self, item1: WardrobeItem, item2: WardrobeItem) -> float:
        """Calculate fabric compatibility"""
        harmonious_pairs = {
            Fabric.COTTON: [Fabric.DENIM, Fabric.COTTON],
            Fabric.WOOL: [Fabric.LEATHER, Fabric.WOOL],
            Fabric.SILK: [Fabric.COTTON, Fabric.SILK],
            Fabric.DENIM: [Fabric.COTTON, Fabric.LEATHER],
            Fabric.LEATHER: [Fabric.DENIM, Fabric.WOOL, Fabric.LEATHER]
        }
        
        if item1.fabric == item2.fabric:
            return 0.9
        
        if item2.fabric in harmonious_pairs.get(item1.fabric, []):
            return 0.7
        
        return 0.3

    def _calculate_category_complement(self, item1: WardrobeItem, item2: WardrobeItem) -> float:
        """Calculate category compatibility"""
        complementary_categories = {
            ClothingCategory.TOP: [ClothingCategory.BOTTOM, ClothingCategory.DRESS],
            ClothingCategory.BOTTOM: [ClothingCategory.TOP, ClothingCategory.OUTERWEAR],
            ClothingCategory.DRESS: [ClothingCategory.SHOES, ClothingCategory.ACCESSORY],
            ClothingCategory.OUTERWEAR: [ClothingCategory.TOP, ClothingCategory.BOTTOM],
            ClothingCategory.SHOES: [ClothingCategory.BOTTOM, ClothingCategory.DRESS],
            ClothingCategory.ACCESSORY: [ClothingCategory.TOP, ClothingCategory.BOTTOM, ClothingCategory.DRESS]
        }
        
        if item1.category == item2.category:
            return 0.2  # Same category is less complementary
        
        if item2.category in complementary_categories.get(item1.category, []):
            return 0.9
        
        return 0.4

    async def get_recommendations(self, base_item_id: str, user_id: str, max_recommendations: int = 3) -> tuple[List[WardrobeItem], List[float]]:
        """Get AI-powered recommendations for a base item"""
        try:
            db = await get_database()
            
            # Get base item
            base_item_doc = await db.wardrobes.find_one({"_id": base_item_id, "user_id": user_id})
            if not base_item_doc:
                return [], []
            
            base_item = WardrobeItem(**base_item_doc)
            
            # Get all other items from user's wardrobe
            cursor = db.wardrobes.find({
                "user_id": user_id,
                "_id": {"$ne": base_item_id}
            })
            
            other_items = []
            async for item_doc in cursor:
                other_items.append(WardrobeItem(**item_doc))
            
            if not other_items:
                return [], []
            
            # Calculate compatibility scores
            recommendations = []
            for item in other_items:
                score = await self._calculate_compatibility_score(base_item, item)
                recommendations.append((item, score))
            
            # Sort by score and return top recommendations
            recommendations.sort(key=lambda x: x[1], reverse=True)
            top_recommendations = recommendations[:max_recommendations]
            
            recommended_items = [item for item, score in top_recommendations]
            scores = [score for item, score in top_recommendations]
            
            return recommended_items, scores
            
        except Exception as e:
            logger.error(f"Error getting recommendations: {e}")
            return [], []

    async def _calculate_compatibility_score(self, item1: WardrobeItem, item2: WardrobeItem) -> float:
        """Calculate overall compatibility score between two items"""
        color_score = self._calculate_color_compatibility(item1, item2)
        occasion_score = self._calculate_occasion_match(item1, item2)
        fabric_score = self._calculate_fabric_harmony(item1, item2)
        category_score = self._calculate_category_complement(item1, item2)
        
        # Calculate style vector similarity if available
        style_score = 0.5  # Default middle score
        if item1.style_vector and item2.style_vector:
            try:
                vec1 = np.array(item1.style_vector[:10])
                vec2 = np.array(item2.style_vector[:10])
                style_score = cosine_similarity([vec1], [vec2])[0][0]
                style_score = (style_score + 1) / 2  # Normalize to 0-1
            except:
                style_score = 0.5
        
        # Weighted combination
        total_score = (
            color_score * self.style_weights['color_compatibility'] +
            occasion_score * self.style_weights['occasion_match'] +
            fabric_score * self.style_weights['fabric_harmony'] +
            category_score * self.style_weights['category_complement'] +
            style_score * self.style_weights['style_vector']
        )
        
        return min(total_score * 100, 100)  # Convert to 0-100 scale

    async def generate_style_vector(self, item: WardrobeItem) -> List[float]:
        """Generate style vector for a new item using ML techniques"""
        # This is a simplified version - in production, you'd use a trained model
        features = self._create_feature_vector(item)
        
        # Use PCA or similar dimensionality reduction for style vectors
        # For now, we'll use a simple random vector based on features
        np.random.seed(hash(item.name + item.color) % 2**32)
        style_vector = np.random.random(20).tolist()
        
        return style_vector
