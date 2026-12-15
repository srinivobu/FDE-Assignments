# User authentication module
import hashlib
import re

class UserAuth:
    def __init__(self):
        self.users = {}
    
    def register_user(self, email, password):
        # Store user with hashed password
        hashed = hashlib.sha256(password.encode()).hexdigest()
        self.users[email] = hashed
        return True
    
    def login(self, email, password):
        if email not in self.users:
            return False
        hashed = hashlib.sha256(password.encode()).hexdigest()
        return self.users[email] == hashed
    
    def verify_email(self, email):
        # Basic email validation
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, email)
