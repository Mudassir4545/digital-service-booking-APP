"""Hardcoded users for demo authentication."""

from typing import Dict, Optional
from pydantic import BaseModel


class User(BaseModel):
    """User model."""
    userId: str
    username: str
    email: str
    name: str
    phone: Optional[str] = None


# Hardcoded user database
USERS_DB: Dict[str, Dict[str, str]] = {
    "john_doe": {
        "password": "password123",
        "userId": "user_john_001",
        "username": "john_doe",
        "email": "john.doe@email.com",
        "name": "John Doe",
        "phone": "+1-555-0101"
    },
    "jane_smith": {
        "password": "password456",
        "userId": "user_jane_002",
        "username": "jane_smith",
        "email": "jane.smith@email.com",
        "name": "Jane Smith",
        "phone": "+1-555-0102"
    }
}


def authenticate_user(username: str, password: str) -> Optional[User]:
    """
    Authenticate user with username and password.

    Args:
        username: Username to authenticate
        password: Password to check

    Returns:
        User object if authenticated, None otherwise
    """
    user_data = USERS_DB.get(username)

    if not user_data:
        return None

    if user_data["password"] != password:
        return None

    # Return User object (excluding password)
    return User(
        userId=user_data["userId"],
        username=user_data["username"],
        email=user_data["email"],
        name=user_data["name"],
        phone=user_data.get("phone")
    )


def get_user_by_id(user_id: str) -> Optional[User]:
    """Get user by userId."""
    for user_data in USERS_DB.values():
        if user_data["userId"] == user_id:
            return User(
                userId=user_data["userId"],
                username=user_data["username"],
                email=user_data["email"],
                name=user_data["name"],
                phone=user_data.get("phone")
            )
    return None
