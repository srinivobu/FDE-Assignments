# database/connection.py
"""Database connection management."""

from settings import DB_HOST, DB_PORT, DB_NAME, DB_USER

class DatabaseConnection:
    def __init__(self):
        self.host = DB_HOST
        self.port = DB_PORT
        self.name = DB_NAME
        self.user = DB_USER
    
    def connect(self):
        """Establish connection to DB_HOST."""
        print(f"Connecting to {self.host}:{self.port}")
        # Connection logic here
        
    def get_connection_string(self):
        """Return connection string using DB_HOST."""
        return f"postgresql://{self.user}@{self.host}:{self.port}/{self.name}"
