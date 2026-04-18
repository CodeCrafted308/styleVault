from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from datetime import timedelta
from typing import List

from ..models.user import User, UserCreate, UserLogin, Token, UserRole
from ..auth.security import (
    authenticate_user, create_access_token, get_password_hash,
    get_current_active_user, ACCESS_TOKEN_EXPIRE_MINUTES
)
from ..database import get_database
from ..auth.rbac import check_permission, Permission
from bson import ObjectId

router = APIRouter(prefix="/auth", tags=["authentication"])

@router.post("/register", response_model=User)
async def register(user: UserCreate):
    """Register a new user"""
    db = await get_database()
    
    # Check if user already exists
    existing_user = await db.users.find_one({
        "$or": [{"email": user.email}, {"username": user.username}]
    })
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email or username already registered"
        )
    
    # Create new user
    hashed_password = get_password_hash(user.password)
    user_dict = user.dict()
    user_dict.pop("password")
    user_dict["hashed_password"] = hashed_password
    user_dict["is_active"] = True
    user_dict["assigned_clients"] = []
    
    result = await db.users.insert_one(user_dict)
    created_user = await db.users.find_one({"_id": result.inserted_id})
    
    # Convert ObjectId to string for response
    created_user_dict = dict(created_user)
    created_user_dict["id"] = str(created_user["_id"])
    created_user_dict.pop("_id")
    
    return User(**created_user_dict)

@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """Login user and return access token"""
    db = await get_database()
    
    # Authenticate user
    user = await authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Create access token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "role": user.role.value},
        expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me", response_model=User)
async def read_users_me(current_user: User = Depends(get_current_active_user)):
    """Get current user profile"""
    return current_user

@router.put("/me", response_model=User)
async def update_user_me(
    user_update: dict,
    current_user: User = Depends(get_current_active_user)
):
    """Update current user profile"""
    db = await get_database()
    
    # Check permissions
    if not check_permission(current_user.role, Permission.UPDATE_OWN_PROFILE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    # Remove sensitive fields
    if "password" in user_update:
        del user_update["password"]
    if "role" in user_update and current_user.role != UserRole.STYLIST:
        del user_update["role"]
    
    # Update user
    await db.users.update_one(
        {"_id": ObjectId(str(current_user.id))},
        {"$set": user_update}
    )
    
    updated_user = await db.users.find_one({"_id": ObjectId(str(current_user.id))})
    updated_user_dict = dict(updated_user)
    updated_user_dict["id"] = str(updated_user["_id"])
    updated_user_dict.pop("_id")
    
    return User(**updated_user_dict)

@router.post("/assign-client", response_model=dict)
async def assign_client_to_stylist(
    client_email: str,
    current_user: User = Depends(get_current_active_user)
):
    """Assign a client to a stylist (stylist only)"""
    if current_user.role != UserRole.STYLIST:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only stylists can assign clients"
        )
    
    db = await get_database()
    
    # Find client
    client = await db.users.find_one({"email": client_email, "role": UserRole.CLIENT})
    if not client:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Client not found"
        )
    
    # Check if already assigned
    client_id = str(client["_id"])
    if client_id in current_user.assigned_clients:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Client already assigned"
        )
    
    # Assign client to stylist
    await db.users.update_one(
        {"_id": ObjectId(str(current_user.id))},
        {"$push": {"assigned_clients": client_id}}
    )
    
    return {"message": f"Client {client_email} assigned successfully"}

@router.get("/my-clients", response_model=List[User])
async def get_my_clients(current_user: User = Depends(get_current_active_user)):
    """Get list of assigned clients (stylist only)"""
    if current_user.role != UserRole.STYLIST:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only stylists can view assigned clients"
        )
    
    db = await get_database()
    
    # Get assigned clients
    clients = []
    if current_user.assigned_clients:
        cursor = db.users.find({
            "_id": {"$in": [ObjectId(cid) for cid in current_user.assigned_clients]}
        })
        
        async for client_doc in cursor:
            client_dict = dict(client_doc)
            client_dict["id"] = str(client_doc["_id"])
            client_dict.pop("_id")
            clients.append(User(**client_dict))
    
    return clients
