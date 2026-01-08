"""
Simple script to run the Volvo DSB Chatbot.

Usage:
    python run.py
"""

import uvicorn
from app.config import get_settings

if __name__ == "__main__":
    settings = get_settings()

    print("=" * 60)
    print("Volvo DSB AI Chatbot - Production Ready")
    print("=" * 60)
    print(f"Mode: {'MOCK DATA (Development)' if settings.USE_MOCK_API else 'REAL API (Production)'}")
    print(f"URL: http://{settings.HOST}:{settings.PORT}")
    print(f"API Docs: http://{settings.HOST}:{settings.PORT}/api/docs")
    print("=" * 60)
    print("\nPress Ctrl+C to stop the server\n")

    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )
