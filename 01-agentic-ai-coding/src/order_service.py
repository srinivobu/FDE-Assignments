# services/order_service.py
"""Order service business logic."""

from settings import DB_HOST, API_TIMEOUT
from connection import DatabaseConnection

class OrderService:
    def __init__(self):
        self.db = DatabaseConnection()
        self.timeout = API_TIMEOUT
        self.db_host = DB_HOST
    
    def get_orders(self, user_id):
        """Get orders from DB_HOST with API_TIMEOUT."""
        print(f"Fetching orders from {self.db_host} with {self.timeout}s timeout")
        return []
    
    def create_order(self, order_data):
        """Create order using both DB_HOST and API_TIMEOUT."""
        return {}
