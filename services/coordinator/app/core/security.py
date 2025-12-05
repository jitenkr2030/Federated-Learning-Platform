"""
Security utilities for authentication and authorization
"""
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from fastapi import HTTPException, Security, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, APIKeyHeader
from jose import JWTError, jwt
from passlib.context import CryptContext
import secrets
import hashlib
import hmac
import logging

from .config import settings

logger = logging.getLogger("coordinator.security")

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Security schemes
bearer_scheme = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name=settings.API_KEY_HEADER, auto_error=False)


def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """Create a JWT access token"""
    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta or timedelta(hours=settings.JWT_EXPIRATION_HOURS)
    )
    to_encode.update({"exp": expire, "iat": datetime.utcnow()})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> Dict[str, Any]:
    """Decode and validate a JWT token"""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM]
        )
        return payload
    except JWTError as e:
        logger.warning(f"Token decode error: {e}")
        raise HTTPException(status_code=401, detail="Invalid token")


async def verify_token(
    credentials: HTTPAuthorizationCredentials = Security(bearer_scheme)
) -> Dict[str, Any]:
    """Verify JWT token from Authorization header"""
    if not credentials:
        raise HTTPException(status_code=401, detail="Missing authorization header")
    return decode_token(credentials.credentials)


async def verify_api_key(
    api_key: str = Security(api_key_header)
) -> str:
    """Verify API key from header"""
    if not api_key:
        raise HTTPException(status_code=401, detail="Missing API key")
    # In production, validate against database
    if not validate_api_key(api_key):
        raise HTTPException(status_code=401, detail="Invalid API key")
    return api_key


def validate_api_key(api_key: str) -> bool:
    """Validate API key against stored keys"""
    # TODO: Implement database lookup
    # For now, use constant-time comparison against env var
    expected = settings.SECRET_KEY
    return hmac.compare_digest(api_key, expected)


def generate_api_key() -> str:
    """Generate a new API key"""
    return secrets.token_urlsafe(32)


def generate_client_secret() -> str:
    """Generate a client secret for FL clients"""
    return secrets.token_hex(32)


def hash_client_id(client_id: str) -> str:
    """Create a deterministic hash of client ID for privacy"""
    return hashlib.sha256(
        f"{client_id}{settings.SECRET_KEY}".encode()
    ).hexdigest()[:16]


class RBACPermission:
    """Role-Based Access Control permissions"""
    
    ADMIN = "admin"
    CONSORTIUM_ADMIN = "consortium_admin"
    CLIENT_MANAGER = "client_manager"
    VIEWER = "viewer"
    
    PERMISSIONS = {
        ADMIN: ["*"],
        CONSORTIUM_ADMIN: [
            "rounds:read", "rounds:write", "rounds:delete",
            "clients:read", "clients:write",
            "models:read", "models:write",
            "metrics:read"
        ],
        CLIENT_MANAGER: [
            "rounds:read",
            "clients:read", "clients:write",
            "models:read",
            "metrics:read"
        ],
        VIEWER: [
            "rounds:read",
            "clients:read",
            "models:read",
            "metrics:read"
        ]
    }
    
    @classmethod
    def has_permission(cls, role: str, permission: str) -> bool:
        """Check if a role has a specific permission"""
        perms = cls.PERMISSIONS.get(role, [])
        return "*" in perms or permission in perms


def require_permission(permission: str):
    """Decorator to require a specific permission"""
    async def permission_checker(
        token_data: Dict[str, Any] = Depends(verify_token)
    ) -> Dict[str, Any]:
        role = token_data.get("role", "viewer")
        if not RBACPermission.has_permission(role, permission):
            raise HTTPException(
                status_code=403,
                detail=f"Permission denied: {permission} required"
            )
        return token_data
    return permission_checker
