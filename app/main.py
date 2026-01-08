"""
Volvo DSB AI Chatbot - Main FastAPI Application

"""

import logging
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import conversation, conversation_langgraph, health, auth
from app.config import get_settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Get settings
settings = get_settings()
LLM_CONFIGURED = bool(settings.ANTHROPIC_API_KEY and settings.ANTHROPIC_API_KEY != "your-api-key-here")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info(f"Starting {settings.PROJECT_NAME} v{settings.VERSION}")
    logger.info(f"API Mode: {'MOCK' if settings.USE_MOCK_API else 'REAL'}")
    logger.info(f"Debug Mode: {settings.DEBUG}")
    logger.info(f"State Storage: {'Memory' if not settings.USE_REDIS else 'Redis'}")

    if not settings.USE_MOCK_API:
        logger.warning("Running in REAL API mode - ensure GraphQL credentials are configured!")
    else:
        logger.info("Running in MOCK mode - perfect for development and testing")

    if LLM_CONFIGURED:
        logger.info(f"LangGraph + Claude API enabled (Model: {settings.LLM_MODEL})")
        logger.info(f"   Use endpoint: POST /api/v1/conversation/message (with LLM)")
        logger.info(f"   Using {'mock' if settings.USE_MOCK_API else 'real'} data service with LLM responses {'(no GraphQL calls)' if settings.USE_MOCK_API else '(with GraphQL)'}")
    else:
        logger.info("   Using basic pattern-based conversation")
        logger.info(f"   Using endpoint: POST /api/v1/message")

    yield

    # Shutdown
    logger.info("Shutting down...")


# Create FastAPI app with lifespan
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Production-ready Volvo service booking chatbot with easy API switching",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers (choose one conversation route to avoid collisions)
app.include_router(health.router)
app.include_router(auth.router)  # Authentication endpoints
# Use LangGraph+Claude whenever an API key is present (MockDataService will be used when USE_MOCK_API=true)
if LLM_CONFIGURED:
    app.include_router(conversation_langgraph.router)  # LangGraph + Claude API
else:
    app.include_router(conversation.router)  # Simple pattern-based flow

# Mount static files
static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


# Startup events moved to lifespan context manager above


@app.get("/", response_class=HTMLResponse)
async def root():
    """
    Serve the chat UI.

    Returns the main HTML page with the chat interface.
    """
    html_file = Path(__file__).parent / "static" / "index.html"

    if html_file.exists():
        return html_file.read_text()
    else:
        return """
        <html>
            <head><title>Volvo DSB Chatbot</title></head>
            <body>
                <h1>Volvo DSB AI Chatbot</h1>
                <p>Chat UI not found. Please create app/static/index.html</p>
                <p>API Documentation: <a href="/api/docs">/api/docs</a></p>
            </body>
        </html>
        """


@app.get("/api")
async def api_info():
    """
    API information endpoint.

    Returns basic API information and available endpoints.
    """
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "mode": "mock" if settings.USE_MOCK_API else "real",
        "endpoints": {
            "health": "/health",
            "chat_simple": "/api/v1/conversation/message (pattern-based, no LLM)",
            "chat_langgraph": "/api/v1/conversation/message (LangGraph + Claude API)",
            "docs": "/api/docs",
        },
        "llm_enabled": not settings.USE_MOCK_API and LLM_CONFIGURED,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
