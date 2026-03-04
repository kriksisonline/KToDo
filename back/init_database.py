#!/usr/bin/env python3
"""
Database initialization script for TGShop

Usage:
    python init_database.py              # Initialize fresh database
    python init_database.py --reset      # Drop all tables and reinitialize
"""

import sys
import argparse
import logging
from db import SQLiteDatabase
from models import ALL_MODELS

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)


def init_database(db: SQLiteDatabase, reset: bool = False):
    """Initialize database with all models"""
    
    if reset:
        logger.warning("RESETTING DATABASE - All data will be lost!")
        for model in ALL_MODELS:
            try:
                db.execute(f"DROP TABLE IF EXISTS {model.table_name}")
                logger.info(f"Dropped table: {model.table_name}")
            except Exception as e:
                logger.error(f"Error dropping {model.table_name}: {e}")
    
    # Initialize models
    db.init_models(ALL_MODELS)
    logger.info("✅ Database initialized successfully!")

     


def show_database_info(db: SQLiteDatabase):
    """Display database information"""
    logger.info("\nDatabase Information:")
    
    for model in ALL_MODELS:
        if db.table_exists(model.table_name):
            count = db.execute(
                f"SELECT COUNT(*) as count FROM {model.table_name}"
            ).fetchone()['count']
            logger.info(f"   {model.table_name}: {count} rows")
        else:
            logger.info(f"   {model.table_name}: NOT CREATED")


def main():
    parser = argparse.ArgumentParser(description='Initialize TGShop database')
    parser.add_argument('--reset', action='store_true', help='Drop all tables before initializing')
    parser.add_argument('--seed', action='store_true', help='Seed with sample data')
    parser.add_argument('--info', action='store_true', help='Show database information')
    parser.add_argument('--db-name', default='todo', help='Database name (default: mmdb)')
    
    args = parser.parse_args()
    
    # Initialize database connection
    db = SQLiteDatabase(args.db_name)
    
    try:
        if args.info:
            show_database_info(db)
        else:
            # Initialize database
            init_database(db, reset=args.reset)
            
            # Show info
            show_database_info(db)
            
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()