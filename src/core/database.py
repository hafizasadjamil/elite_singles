"""Database connection and queries"""

import logging
from typing import Dict, Any, Optional
import asyncpg
from .config import config


logger = logging.getLogger(__name__)


class Database:
    """Database connection pool and operations"""
    
    def __init__(self):
        self.pool: Optional[asyncpg.Pool] = None
    
    async def connect(self) -> None:
        """Create database connection pool"""
        try:
            self.pool = await asyncpg.create_pool(
                config.database_url,
                min_size=5,
                max_size=20
            )
            logger.info("Database connection pool created")
        except Exception as e:
            logger.error(f"Failed to create database pool: {e}")
            raise
    
    async def disconnect(self) -> None:
        """Close database connection pool"""
        if self.pool:
            await self.pool.close()
            self.pool = None
            logger.info("Database connection pool closed")
    
    async def get_profile(self, profile_id: str) -> Optional[Dict[str, Any]]:
        """Get profile data from database"""
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT profile_id, data, state, updated_at FROM profiles WHERE profile_id = $1",
                profile_id
            )
            
            if row:
                result = dict(row)
                # Parse JSON data if it's a string
                if isinstance(result.get('data'), str):
                    import json
                    result['data'] = json.loads(result['data'])
                elif result.get('data') is None:
                    result['data'] = {}
                return result
            return None
    
    async def save_profile(self, profile_id: str, profile_data: Dict[str, Any]) -> None:
        """Save or update profile data"""
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            import json
            # Assuming profiles table has columns matching profile_data keys
            # This is a simplified version - adjust based on actual schema
            await conn.execute(
                """
                INSERT INTO profiles (profile_id, data, updated_at)
                VALUES ($1, $2::jsonb, NOW())
                ON CONFLICT (profile_id) 
                DO UPDATE SET data = $2::jsonb, updated_at = NOW()
                """,
                profile_id,
                json.dumps(profile_data)
            )
    
    async def update_profile_field(self, profile_id: str, field: str, value: Any) -> None:
        """Update a specific field in profile data"""
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            import json
            await conn.execute(
                """
                UPDATE profiles 
                SET data = jsonb_set(data, $2::text[], $3::jsonb, true), updated_at = NOW()
                WHERE profile_id = $1
                """,
                profile_id,
                [field],
                json.dumps(value)
            )
    
    async def get_profile_state(self, profile_id: str) -> Optional[str]:
        """Get current state of a profile (e.g., 'creating', 'swiping', 'messaging')"""
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT state FROM profiles WHERE profile_id = $1",
                profile_id
            )
            
            if row:
                return row['state']
            return None
    
    async def set_profile_state(self, profile_id: str, state: str) -> None:
        """Set profile state"""
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE profiles SET state = $1, updated_at = NOW() WHERE profile_id = $2",
                state,
                profile_id
            )

