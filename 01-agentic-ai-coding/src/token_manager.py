# auth/token_manager.py
"""JWT token management for user authentication."""

import logging
import jwt
from datetime import datetime, timedelta
from typing import Optional, Dict

logger = logging.getLogger(__name__)

class TokenManager:
    """Manages JWT token generation, validation, and refresh."""
    
    # SECRET is hardcoded but should be from environment
    SECRET_KEY = "my-secret-key-12345"
    ALGORITHM = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES = 30
    
    @classmethod
    def generate_token(cls, user_id: int, email: str) -> str:
        """Generate a JWT access token.
        
        Args:
            user_id: User identifier
            email: User email address
            
        Returns:
            JWT token string
        """
        logger.info(f"Generating token for user: id={user_id}, email={email}")
        
        # FIX: Calculate expiration and include in payload
        expiration = datetime.utcnow() + timedelta(minutes=cls.ACCESS_TOKEN_EXPIRE_MINUTES)
        
        payload = {
            'user_id': user_id,
            'email': email,
            'iat': datetime.utcnow().timestamp(),
            'exp': expiration.timestamp(),  # FIX: Include expiration claim
        }
        
        token = jwt.encode(payload, cls.SECRET_KEY, algorithm=cls.ALGORITHM)
        logger.debug(f"Token generated: {token[:20]}... (expires at {expiration})")
        return token
    
    @classmethod
    def validate_token(cls, token: str) -> Optional[Dict]:
        """Validate a JWT token and return payload.
        
        Args:
            token: JWT token string
            
        Returns:
            Token payload if valid, None if invalid or expired
        """
        try:
            logger.debug(f"Validating token: {token[:20]}...")
            
            # BUG: decode() returns payload but we're not catching expired tokens
            # because 'exp' was never in the payload!
            payload = jwt.decode(token, cls.SECRET_KEY, algorithms=[cls.ALGORITHM])
            
            logger.info(f"Token valid for user: {payload.get('user_id')}")
            return payload
        except jwt.ExpiredSignatureError:
            logger.warning("Token has expired")
            return None
        except jwt.InvalidTokenError as e:
            logger.error(f"Invalid token: {e}")
            return None
    
    @classmethod
    def refresh_token(cls, token: str) -> Optional[str]:
        """Refresh an expired token.
        
        Args:
            token: Original JWT token
            
        Returns:
            New JWT token or None if original is invalid or expired
        """
        logger.info("Refreshing token")
        
        try:
            # FIX: Remove verify_exp=False to properly enforce token expiration
            # Only non-expired tokens can be refreshed
            payload = jwt.decode(
                token, 
                cls.SECRET_KEY, 
                algorithms=[cls.ALGORITHM]
                # FIX: Let JWT library verify expiration automatically
            )
            
            # Generate new token with same user data
            new_token = cls.generate_token(
                user_id=payload['user_id'],
                email=payload['email']
            )
            logger.info(f"Token refreshed for user: {payload['user_id']}")
            return new_token
        except jwt.ExpiredSignatureError:
            # FIX: Now properly catches expired tokens
            logger.warning(f"Cannot refresh expired token")
            return None
        except jwt.InvalidTokenError as e:
            logger.error(f"Cannot refresh invalid token: {e}")
            return None
