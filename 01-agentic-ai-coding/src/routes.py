# api/routes.py
"""API route handlers."""

from settings import API_TIMEOUT

@app.get("/users")
def get_users():
    """Fetch users with API_TIMEOUT."""
    timeout = API_TIMEOUT
    # Route logic with timeout
    return {}

@app.post("/orders")
def create_order():
    """Create order with API_TIMEOUT."""
    # Uses API_TIMEOUT for request timeout
    return {}
