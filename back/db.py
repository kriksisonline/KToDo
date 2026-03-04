import os
import sqlite3
from contextlib import contextmanager
from typing import List, Dict, Optional
import logging
import datetime
import hashlib

logger = logging.getLogger(__name__)


class SQLiteDatabase:
    def __init__(self, db_name):
        root_dir = os.path.dirname(os.path.abspath(__file__))
        db_folder = os.path.join(root_dir, 'db')
        os.makedirs(db_folder, exist_ok=True)
        self.db_path = os.path.join(db_folder, f"{db_name}.db")
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row  # Enable column access by name
        self.cursor = self.conn.cursor()
        
        # Enable foreign keys
        self.execute("PRAGMA foreign_keys = ON")
        
    def execute(self, query, params=None):
        if params is None:
            params = ()
        self.cursor.execute(query, params)
        self.conn.commit()
        return self.cursor
    def execute_nc(self, query, params=None):
        if params is None:
            params = ()
        self.cursor.execute(query, params)
        return self.cursor
    def begin(self):
        self.conn.execute("BEGIN")

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()
    
    def executemany(self, query, seq_of_params):
        self.cursor.executemany(query, seq_of_params)
        self.conn.commit()
        return self.cursor
    
    @contextmanager
    def transaction(self):
        """Context manager for database transactions"""
        try:
            self.conn.execute("BEGIN")
            yield self
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Transaction rolled back: {e}")
            raise
    


    def init_models(self, models: List):
        """
        Initialize database tables from model definitions.
        
        Args:
            models: List of model classes (e.g., [User, Product, Order])
        """
        logger.info(f"Initializing {len(models)} database models...")
        
        for model in models:
            try:
                create_query = model.get_create_query()
                self.execute(create_query)
                logger.info(f"✓ Created table: {model.table_name}")
                
                for index_query in model.get_index_queries():
                    self.execute(index_query)
                
                if model.indexes:
                    logger.info(f"  ✓ Created {len(model.indexes)} indexes")
                    
            except Exception as e:
                logger.error(f"✗ Failed to create {model.table_name}: {e}")
                raise
        
        logger.info("Database initialization complete!")
    
    def create_table(self, table_name, columns):
        """
        columns: dict of column_name: column_type
        Example: {'id': 'INTEGER PRIMARY KEY', 'name': 'TEXT'}
        """
        cols = ', '.join([f"{col} {ctype}" for col, ctype in columns.items()])
        query = f"CREATE TABLE IF NOT EXISTS {table_name} ({cols})"
        self.execute(query)
    
    def insert_row(self, table_name, data, columns=None):
        """
        Insert a single row into a table.
        data: dict of column_name -> value, or a sequence of values (tuple/list) if columns is provided.
        columns: sequence of column names when data is a sequence.
        Returns the last inserted row id.
        """
        if isinstance(data, dict):
            cols = ', '.join(data.keys())
            placeholders = ', '.join(['?'] * len(data))
            params = tuple(data.values())
        else:
            if columns is None:
                raise ValueError("When data is a sequence, 'columns' must be provided.")
            cols = ', '.join(columns)
            placeholders = ', '.join(['?'] * len(columns))
            params = tuple(data)
        query = f"INSERT OR IGNORE INTO {table_name} ({cols}) VALUES ({placeholders})"
        cursor = self.execute(query, params)
        return cursor.lastrowid
    
    def fetchall(self):
        """Fetch all results as list of Row objects (dict-like)"""
        return self.cursor.fetchall()
    
    def fetchone(self):
        """Fetch one result as Row object (dict-like)"""
        return self.cursor.fetchone()
    
    def fetchall_dict(self):
        """Fetch all results as list of dictionaries"""
        rows = self.cursor.fetchall()
        return [dict(row) for row in rows] if rows else []
    
    def fetchone_dict(self):
        """Fetch one result as dictionary"""
        row = self.cursor.fetchone()
        return dict(row) if row else None
    
    def update_row(self, table_name, updates, where_clause, where_params=()):
        """
        updates: dict of column_name: new_value
        where_clause: SQL WHERE condition as a string, e.g. "id = ?"
        where_params: tuple of values to replace ? in WHERE clause
        """
        set_clause = ', '.join([f"{col} = ?" for col in updates.keys()])
        params = tuple(updates.values()) + tuple(where_params)
        query = f"UPDATE {table_name} SET {set_clause} WHERE {where_clause}"
        self.execute(query, params)
    
    def delete_row(self, table_name, where_clause, where_params=()):
        """Delete rows matching the WHERE clause"""
        query = f"DELETE FROM {table_name} WHERE {where_clause}"
        self.execute(query, where_params)
    
    def table_exists(self, table_name: str) -> bool:
        """Check if a table exists"""
        result = self.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table_name,)
        ).fetchone()
        return result is not None
    
    def get_table_info(self, table_name: str) -> List[Dict]:
        """Get column information for a table"""
        result = self.execute(f"PRAGMA table_info({table_name})").fetchall()
        return [dict(row) for row in result]
    
    def vacuum(self):
        """Optimize database file size"""
        self.conn.execute("VACUUM")
        logger.info("Database vacuumed")
    
    def backup(self, backup_path: str):
        """Backup database to another file"""
        backup_conn = sqlite3.connect(backup_path)
        self.conn.backup(backup_conn)
        backup_conn.close()
        logger.info(f"Database backed up to {backup_path}")
    
    def close(self):
        """Close database connection"""
        self.conn.close()
        logger.info("Database connection closed")


# Helper functions for common operations
