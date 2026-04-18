from datetime import datetime, timedelta
from typing import Optional, Union
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from .rbac import check_permission
from ..models.user import User, UserRole, TokenData
from ..database import get_database
from bson import ObjectId

SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def authenticate_user(db, email: str, password: str) -> Optional[User]:
    user = await db.users.find_one({"email": email})
    if not user:
        return None
    if not verify_password(password, user["hashed_password"]):
        return None
    
    user_dict = dict(user)
    user_dict["id"] = str(user["_id"])
    return User(**user_dict)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username, role=UserRole(role))
    except JWTError:
        raise credentials_exception
    
    db = await get_database()
    user = await db.users.find_one({"username": username})
    if user is None:
        raise credentials_exception
    
    user_dict = dict(user)
    user_dict["id"] = str(user["_id"])
    user_dict["role"] = UserRole(user_dict.get("role", "client"))
    return User(**user_dict)

async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user

# Role-based access control dependencies
def require_role(required_role: UserRole):
    async def role_checker(current_user: User = Depends(get_current_active_user)):
        if current_user.role != required_role and current_user.role != UserRole.STYLIST:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions"
            )
        return current_user
    return role_checker

def require_stylist():
    return require_role(UserRole.STYLIST)

def require_client():
    return require_role(UserRole.CLIENT)

# Resource-based permissions for stylists
async def can_access_client_wardrobe(
    client_id: str,
    current_user: User = Depends(get_current_active_user)
) -> User:
    """Check if stylist can access client's wardrobe"""
    if current_user.role == UserRole.CLIENT:
        # Clients can only access their own wardrobe
        if str(current_user.id) != client_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot access other client's wardrobe"
            )
    elif current_user.role == UserRole.STYLIST:
        # Stylists can access their assigned clients
        if client_id not in current_user.assigned_clients:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Client not assigned to this stylist"
            )
    
    return current_user
