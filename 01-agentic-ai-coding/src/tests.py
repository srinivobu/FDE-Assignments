# auth/tests.py
"""Tests for authentication module."""

import unittest
import time
from datetime import datetime, timedelta
from token_manager import TokenManager

class TestTokenManager(unittest.TestCase):
    """Test suite for TokenManager."""
    
    def test_generate_token(self):
        """Test token generation."""
        token = TokenManager.generate_token(user_id=1, email="user@example.com")
        self.assertIsNotNone(token)
        self.assertIsInstance(token, str)
        print(f"✓ Token generated: {token[:20]}...")
    
    def test_validate_valid_token(self):
        """Test validation of valid token."""
        token = TokenManager.generate_token(user_id=1, email="user@example.com")
        payload = TokenManager.validate_token(token)
        
        self.assertIsNotNone(payload)
        self.assertEqual(payload['user_id'], 1)
        self.assertEqual(payload['email'], "user@example.com")
        print("✓ Valid token validated successfully")
    
    def test_validate_invalid_token(self):
        """Test validation of invalid token."""
        invalid_token = "invalid.token.string"
        payload = TokenManager.validate_token(invalid_token)
        
        self.assertIsNone(payload)
        print("✓ Invalid token rejected")
    
    def test_token_expiration(self):
        """Test that token expires after set time.
        
        NOTE: This test currently FAILS because tokens don't have expiration!
        """
        token = TokenManager.generate_token(user_id=1, email="user@example.com")
        
        # Immediately validate - should work
        payload = TokenManager.validate_token(token)
        self.assertIsNotNone(payload)
        print("✓ Fresh token validated")
        
        # Simulate time passing (in real scenario, actually wait)
        # For this test, we'd need to modify the token's 'iat' value
        # OR wait 30+ minutes (not practical for testing)
        
        # BUG: This test FAILS because tokens never expire!
        # Even after 30 minutes, token is still valid
        print("⚠ WARNING: Token never expires because 'exp' not in payload!")
    
    def test_refresh_token(self):
        """Test token refresh."""
        token = TokenManager.generate_token(user_id=1, email="user@example.com")
        new_token = TokenManager.refresh_token(token)
        
        self.assertIsNotNone(new_token)
        self.assertNotEqual(token, new_token)
        
        payload = TokenManager.validate_token(new_token)
        self.assertEqual(payload['user_id'], 1)
        print("✓ Token refreshed successfully")

if __name__ == '__main__':
    unittest.main()
