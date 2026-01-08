# Volvo Service Booking Chatbot

AI-powered chatbot for Volvo service booking with Claude API and LangGraph.

## Quick Start

### Prerequisites
- Python 3.8+
- Docker (for Redis)
- Anthropic API key

### Installation

1. Install dependencies
```bash
pip install -r requirements.txt
```

2. Configure environment
```bash
cp .env.example .env
# Add your ANTHROPIC_API_KEY to .env
```

3. Start Redis (optional)
```bash
docker-compose up -d
```

4. Run application
```bash
python run.py
```

5. Open browser: `http://localhost:8000`

## Demo Login

```
Username: john_doe
Password: password123
```

## Tech Stack

- **FastAPI** - Web framework
- **Claude API** - AI conversations
- **LangGraph** - Conversation flow
- **Redis** - Data persistence

## Configuration

Edit `.env` file:
- `USE_MOCK_API=true` - Development mode with mock data
- `ANTHROPIC_API_KEY` - Required for AI features
- `USE_REDIS=true` - Enable Redis storage

## API Docs

Visit `http://localhost:8000/api/docs` for interactive API documentation.
