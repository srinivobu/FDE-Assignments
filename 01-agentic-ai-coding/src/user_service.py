# services/user_service.py
"""User service business logic."""

from settings import DB_HOST
from connection import DatabaseConnection

class UserService:
    def __init__(self):
        self.db = DatabaseConnection()
        self.db_host = DB_HOST  # Store DB_HOST for logging
    
    def get_user(self, user_id):
        """Retrieve user from DB_HOST."""
        print(f"Getting user from {self.db_host}")
        return {}
    
    def create_user(self, user_data):
        """Create user in database (uses DB_HOST indirectly)."""
        return {}
