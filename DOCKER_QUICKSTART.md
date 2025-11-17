# NotionRag Docker Quick Start

## Prerequisites
- **Ollama server** running separately (external)
- Docker & Docker Compose installed
- Notion integration token & page ID

## Setup (3 steps)

### 1. Configure Environment
```bash
# Copy template
cp .env.docker .env

# Edit (Windows)
notepad .env

# Edit (Linux/Mac)
nano .env
```

**Required in `.env`:**
```bash
# Your Ollama server URL (external)
OLLAMA_BASE_URL=http://your-ollama-server:11434

# Notion credentials
NOTION_TOKEN=ntn_your_token_here
PAGE_ID=your_page_id_here
```

**Note:** Ollama MUST run on a separate server, not in Docker!

### 2. Build Image
```bash
docker-compose build
```

### 3. Sync Data (First Time)
```bash
docker-compose run --rm notionrag-chatbot embedder
```

### 4. Start Chatbot
```bash
docker-compose up -d

# Check health
curl http://localhost:8002/health
```

## Usage

```bash
# Start chatbot
docker-compose up -d

# Sync Notion data
docker-compose run --rm notionrag-chatbot embedder

# View logs
docker-compose logs -f

# Stop
docker-compose down

# Shell access
docker-compose run --rm notionrag-chatbot shell
```

## Troubleshooting

```bash
# Check Ollama connection
docker-compose run --rm notionrag-chatbot debug

# View logs
docker-compose logs notionrag-chatbot

# Restart
docker-compose restart notionrag-chatbot
```

See README.md for full documentation.
