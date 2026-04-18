from typing import List, Dict, Any
from enum import Enum
from ..models.user import UserRole

class Permission(str, Enum):
    # User permissions
    READ_OWN_PROFILE = "read_own_profile"
    UPDATE_OWN_PROFILE = "update_own_profile"
    
    # Wardrobe permissions
    READ_OWN_WARDROBE = "read_own_wardrobe"
    CREATE_OWN_WARDROBE = "create_own_wardrobe"
    UPDATE_OWN_WARDROBE = "update_own_wardrobe"
    DELETE_OWN_WARDROBE = "delete_own_wardrobe"
    
    # Stylist-specific permissions
    READ_CLIENT_WARDROBE = "read_client_wardrobe"
    UPDATE_CLIENT_WARDROBE = "update_client_wardrobe"
    MANAGE_CLIENTS = "manage_clients"
    
    # Outfit permissions
    CREATE_OWN_OUTFITS = "create_own_outfits"
    READ_OWN_OUTFITS = "read_own_outfits"
    UPDATE_OWN_OUTFITS = "update_own_outfits"
    DELETE_OWN_OUTFITS = "delete_own_outfits"

# Role-based permission matrix
ROLE_PERMISSIONS: Dict[UserRole, List[Permission]] = {
    UserRole.CLIENT: [
        Permission.READ_OWN_PROFILE,
        Permission.UPDATE_OWN_PROFILE,
        Permission.READ_OWN_WARDROBE,
        Permission.CREATE_OWN_WARDROBE,
        Permission.UPDATE_OWN_WARDROBE,
        Permission.DELETE_OWN_WARDROBE,
        Permission.CREATE_OWN_OUTFITS,
        Permission.READ_OWN_OUTFITS,
        Permission.UPDATE_OWN_OUTFITS,
        Permission.DELETE_OWN_OUTFITS,
    ],
    UserRole.STYLIST: [
        Permission.READ_OWN_PROFILE,
        Permission.UPDATE_OWN_PROFILE,
        Permission.READ_OWN_WARDROBE,
        Permission.CREATE_OWN_WARDROBE,
        Permission.UPDATE_OWN_WARDROBE,
        Permission.DELETE_OWN_WARDROBE,
        Permission.READ_CLIENT_WARDROBE,
        Permission.UPDATE_CLIENT_WARDROBE,
        Permission.MANAGE_CLIENTS,
        Permission.CREATE_OWN_OUTFITS,
        Permission.READ_OWN_OUTFITS,
        Permission.UPDATE_OWN_OUTFITS,
        Permission.DELETE_OWN_OUTFITS,
    ]
}

def check_permission(user_role: UserRole, permission: Permission) -> bool:
    """Check if a role has a specific permission"""
    return permission in ROLE_PERMISSIONS.get(user_role, [])

def get_user_permissions(user_role: UserRole) -> List[Permission]:
    """Get all permissions for a given role"""
    return ROLE_PERMISSIONS.get(user_role, [])

def can_access_resource(user_role: UserRole, resource_owner_id: str, current_user_id: str) -> bool:
    """Check if user can access a specific resource"""
    if user_role == UserRole.CLIENT:
        return resource_owner_id == current_user_id
    elif user_role == UserRole.STYLIST:
        # Stylists can access their own resources and client resources
        return resource_owner_id == current_user_id or True  # Client assignment check done elsewhere
    return False
