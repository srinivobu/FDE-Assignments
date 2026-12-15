# auth/middleware.py
"""Authentication middleware for request handling."""

import logging
from typing import Optional, Dict
from token_manager import TokenManager

logger = logging.getLogger(__name__)

class AuthMiddleware:
    """Middleware to authenticate requests using JWT tokens."""
    
    @staticmethod
    def get_current_user(request) -> Optional[Dict]:
        """Extract and validate token from request.
        
        Args:
            request: HTTP request object with headers
            
        Returns:
            User info from token payload, or None if unauthorized
        """
        logger.debug("Authenticating request")
        
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            logger.warning("No authorization header")
            return None
        
        try:
            # Extract token from "Bearer <token>"
            scheme, token = auth_header.split()
            if scheme.lower() != 'bearer':
                logger.warning(f"Invalid auth scheme: {scheme}")
                return None
            
            # Validate token
            payload = TokenManager.validate_token(token)
            if not payload:
                logger.warning("Token validation failed")
                return None
            
            logger.info(f"User authenticated: {payload.get('user_id')}")
            return payload
            
        except (ValueError, AttributeError) as e:
            logger.error(f"Error parsing auth header: {e}")
            return None
    
    @staticmethod
    def refresh_if_needed(request) -> Optional[str]:
        """Check if token needs refresh and return new token if needed.
        
        Args:
            request: HTTP request with token
            
        Returns:
            New token if refreshed, None otherwise
        """
        logger.debug("Checking if token needs refresh")
        
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return None
        
        try:
            scheme, token = auth_header.split()
            if scheme.lower() != 'bearer':
                return None
            
            # Try to refresh token
            new_token = TokenManager.refresh_token(token)
            if new_token:
                logger.info("Token refreshed in middleware")
            return new_token
            
        except (ValueError, AttributeError):
            return None
