"""
OCEAN OF DATA — Database Setup Script
Run this first to initialize the database.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.database import init_db

if __name__ == "__main__":
    print("Initializing OCEAN OF DATA database...")
    init_db()
    print("✓ Database initialized successfully!")
