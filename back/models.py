"""
Database Models for ToDo App

Each model represents a table with its schema definition.
Models can be initialized using db.init_models(models)
"""

from datetime import datetime
from typing import Dict, List, Any


class BaseModel:
    """Base class for all database models"""
    
    table_name: str = None
    schema: Dict[str, str] = {}
    indexes: List[Dict[str, Any]] = []
    
    @classmethod
    def get_create_query(cls) -> str:
        """Generate CREATE TABLE query"""
        if not cls.table_name or not cls.schema:
            raise ValueError(f"Model {cls.__name__} must define table_name and schema")
        
        columns = ', '.join([f"{col} {dtype}" for col, dtype in cls.schema.items()])
        return f"CREATE TABLE IF NOT EXISTS {cls.table_name} ({columns})"
    
    @classmethod
    def get_index_queries(cls) -> List[str]:
        """Generate CREATE INDEX queries"""
        queries = []
        for idx in cls.indexes:
            name = idx['name']
            columns = ', '.join(idx['columns'])
            unique = 'UNIQUE ' if idx.get('unique', False) else ''
            query = f"CREATE {unique}INDEX IF NOT EXISTS {name} ON {cls.table_name} ({columns})"
            queries.append(query)
        return queries


class User(BaseModel):
    """User tracking table"""
    
    table_name = "users"
    
    schema = {
        "uuid": "TEXT PRIMARY KEY",
        "username": "TEXT NOT NULL",
        "password_hash": "TEXT NOT NULL",
        "first_seen": "TEXT DEFAULT CURRENT_TIMESTAMP",
    }
    
    indexes = [
        {"name": "idx_users_username", "columns": ["username"], "unique": True},
    ]


class Tasks(BaseModel):
    """Task tracking table"""
    
    table_name = "tasks"
    
    schema = {
        "uuid": "TEXT PRIMARY KEY",
        "user_uuid": "TEXT NOT NULL",
        "task_title": "TEXT NOT NULL",
        "task_description": "TEXT",
        "task_media": "BINARY",
        "media_type": "TEXT",
        "media_name": "TEXT",
        "completed": "INTEGER DEFAULT 0",
        "first_seen": "TEXT DEFAULT CURRENT_TIMESTAMP",
    }
    
    indexes = [
        {"name": "idx_tasks_user_uuid", "columns": ["user_uuid"]},
        {"name": "idx_tasks_completed", "columns": ["completed"]},
    ]


    

# Export all models
ALL_MODELS = [
    User,
    Tasks,
    ]