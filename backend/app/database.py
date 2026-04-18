from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING
import os
from dotenv import load_dotenv

load_dotenv()

class Database:
    client: AsyncIOMotorClient = None
    database = None

db = Database()

async def get_database():
    return db.database

async def connect_to_mongo():
    """Create database connection"""
    db.client = AsyncIOMotorClient(
        os.getenv("MONGODB_URL", "mongodb://localhost:27017"),
        maxPoolSize=10,
        minPoolSize=5
    )
    db.database = db.client.StyleVault
    
    # Create indexes for better performance
    await db.database.users.create_index("email", unique=True)
    await db.database.users.create_index("username", unique=True)
    await db.database.wardrobes.create_index([("user_id", ASCENDING)])
    await db.database.wardrobes.create_index([("tags", ASCENDING)])
    await db.database.outfits.create_index([("user_id", ASCENDING)])

async def close_mongo_connection():
    """Close database connection"""
    if db.client:
        db.client.close()
