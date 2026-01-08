"""Authentication API endpoints."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.auth import authenticate_user, User


router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])


class LoginRequest(BaseModel):
    """Login request model."""
    username: str
    password: str

    class Config:
        json_schema_extra = {
            "example": {
                "username": "john_doe",
                "password": "password123"
            }
        }


class LoginResponse(BaseModel):
    """Login response model."""
    success: bool
    userId: str
    user: User
    message: str

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "userId": "user_john_001",
                "user": {
                    "userId": "user_john_001",
                    "username": "john_doe",
                    "email": "john.doe@email.com",
                    "name": "John Doe",
                    "phone": "+1-555-0101"
                },
                "message": "Login successful"
            }
        }


@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest):
    """
    Authenticate user and return user information.

    Hardcoded users for demo:
    - Username: john_doe, Password: password123
    - Username: jane_smith, Password: password456

    Args:
        request: Login credentials

    Returns:
        Login response with user information

    Raises:
        HTTPException: If credentials are invalid
    """
    user = authenticate_user(request.username, request.password)

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    return LoginResponse(
        success=True,
        userId=user.userId,
        user=user,
        message="Login successful"
    )


@router.get("/users")
async def list_demo_users():
    """
    List available demo users (for testing purposes only).

    Returns:
        List of demo usernames
    """
    return {
        "demo_users": [
            {
                "username": "john_doe",
                "password": "password123",
                "name": "John Doe"
            },
            {
                "username": "jane_smith",
                "password": "password456",
                "name": "Jane Smith"
            }
        ],
        "note": "These are hardcoded demo users for testing"
    }
