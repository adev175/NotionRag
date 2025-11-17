# NotionRag - RAG Chatbot with Parent-Child Retrieval

RAG chatbot với Notion integration, ChromaDB vector store, và Parent-Child hierarchical retrieval.

## 🎯 Features

- ✅ **Parent-Child Retrieval** - Lấy toàn bộ context từ parent documents
- ✅ **Multi-stage RAG Pipeline** - Query rewrite, context refine, answer generation
- ✅ **Notion Integration** - Sync pages tự động
- ✅ **Docker Support** - Deploy dễ dàng
- ✅ **Production Ready** - Health checks, monitoring, security hardening

## 🚀 Quick Start

### Prerequisites

1. **Ollama Server** (chạy riêng)
   ```bash
   ollama serve
   ollama pull nomic-embed-text
   ```

2. **Notion Integration**
   - Tạo tại: https://www.notion.so/my-integrations
   - Share pages với integration

3. **Docker & Docker Compose** (cho deployment)

---

## 📦 Installation

### Option 1: Docker (Recommended)

```bash
# 1. Clone repo
git clone <repo-url>
cd NotionRag

# 2. Configure
cp .env.docker .env
nano .env  # Add NOTION_TOKEN, PAGE_ID, OLLAMA_BASE_URL

# 3. Build & Run
docker-compose build
docker-compose run --rm notionrag-chatbot embedder  # Sync Notion data
docker-compose up -d  # Start chatbot

# 4. Test
curl http://localhost:8002/health
```

### Option 2: Local Python

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure
cp .env.example .env
nano .env  # Add credentials

# 3. Sync data
python notion_embedder_ollama.py --page-id YOUR_PAGE_ID

# 4. Run chatbot
python rag_ollama_chatbot.py
```

---

## 🐳 Docker Usage

### Build Image
```bash
docker-compose build
```

### Run Modes

#### 1. Chatbot (Default)
```bash
docker-compose up -d
# API at http://localhost:8002
```

#### 2. Embedder (Sync Notion)
```bash
docker-compose run --rm notionrag-chatbot embedder
```

#### 3. CLI (Interactive)
```bash
docker-compose run --rm notionrag-chatbot cli
```

#### 4. Test (Parent-Child)
```bash
docker-compose run --rm notionrag-chatbot test
```

#### 5. Debug
```bash
docker-compose run --rm notionrag-chatbot debug
```

#### 6. Shell
```bash
docker-compose run --rm notionrag-chatbot shell
```

### View Logs
```bash
docker-compose logs -f notionrag-chatbot
```

### Stop
```bash
docker-compose down
```

---

## ⚙️ Configuration

### Environment Variables (.env)

```bash
# Notion API
NOTION_TOKEN=ntn_your_token
PAGE_ID=your_page_id
NOTION_WORKSPACE_NAME=Notion_Content

# Ollama Server (External)
OLLAMA_BASE_URL=http://your-ollama-server:11434
EMBEDDING_MODEL=nomic-embed-text

# Chatbot
CHATBOT_PORT=8002
LOG_LEVEL=INFO
```

### Parent-Child Retrieval (agents.config.yaml)

```yaml
retriever:
  k: 5
  
  parent_child:
    enabled: true              # Enable hierarchical retrieval
    group_by: "page_id"        # Group by parent document
    top_parents: 3             # Number of parent docs to fetch
    ranking_method: "max_score" # max_score | avg_score | sum_score
    include_neighbors: true    # Include adjacent chunks
    neighbor_distance: 1       # Distance for neighbors
```

**Ranking Methods:**
- `max_score`: Best chunk score
- `avg_score`: Average chunk score  
- `sum_score`: Sum of chunk scores

---

## 🔧 Local Development

### Setup
```bash
pip install -r requirements.txt
cp .env.example .env
```

### Sync Notion Data
```bash
python notion_embedder_ollama.py --page-id YOUR_PAGE_ID
```

### Run Chatbot
```bash
python rag_ollama_chatbot.py
```

### Test Parent-Child
```bash
python test_parent_child.py
```

---

## 📊 Architecture

```
┌─────────────────────────────────────────────┐
│         Ollama Server (External)            │
│              :11434                         │
└──────────────┬──────────────────────────────┘
               │
               │ Embeddings + LLM
               │
┌──────────────▼──────────────────────────────┐
│      NotionRag Container                    │
│                                             │
│  ┌────────────────┐    ┌────────────────┐ │
│  │   Chatbot      │    │   ChromaDB     │ │
│  │   :8002        │◄───│   (Volume)     │ │
│  └────────────────┘    └────────────────┘ │
│                                             │
│  ┌────────────────────────────────────────┐│
│  │  Parent-Child Retrieval Pipeline      ││
│  │  1. Search chunks                     ││
│  │  2. Group by page_id                  ││
│  │  3. Rank parents                      ││
│  │  4. Fetch all chunks from top parents ││
│  │  5. Include neighbors                 ││
│  └────────────────────────────────────────┘│
└─────────────────────────────────────────────┘
```

---

## 🧪 Testing

### Health Check
```bash
curl http://localhost:8002/health
```

### Compare Retrieval Modes
```bash
# In container
docker-compose run --rm notionrag-chatbot test

# Local
python test_parent_child.py
```

### Debug
```bash
# Check collections
python debug_chroma.py

# Test Notion connection
python check_notion.py
```

---

## 🚀 Production Deployment

### Docker Compose
```bash
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### Docker Swarm
```bash
docker swarm init
docker stack deploy -c docker-compose.yml notionrag
```

### Environment Setup
- Set `OLLAMA_BASE_URL` to your Ollama server
- Use Docker secrets for sensitive data
- Configure resource limits in docker-compose.prod.yml
- Enable monitoring and logging

---

## 📁 Project Structure

```
NotionRag/
├── Dockerfile                    # Multi-stage build
├── docker-compose.yml            # Docker setup
├── docker-entrypoint.sh          # Smart entrypoint
├── .env.docker                   # Environment template
│
├── rag_ollama_chatbot.py         # Main chatbot
├── notion_embedder_ollama.py     # Notion sync
├── agents.config.yaml            # Configuration
│
├── chroma_db/                    # Vector database
├── logs/                         # Application logs
│
└── README.md                     # This file
```

---

## 🐛 Troubleshooting

### Cannot reach Ollama server
```bash
# Check Ollama is running
curl http://your-ollama-server:11434/api/tags

# Update .env
OLLAMA_BASE_URL=http://correct-server:11434
```

### No vector database found
```bash
# Run embedder first
docker-compose run --rm notionrag-chatbot embedder
```

### Container keeps restarting
```bash
# Check logs
docker-compose logs notionrag-chatbot

# Debug mode
docker-compose run --rm notionrag-chatbot debug
```

### Permission denied
```bash
sudo chown -R $USER:$USER chroma_db/ logs/
```

---

## 📚 Additional Resources

- **Parent-Child Retrieval**: See `PARENT_CHILD_RETRIEVAL.md`
- **Setup Guide**: See `FIX_COMPLETE.md`
- **API Docs**: Check `/health` endpoint for status

---

## 🎯 Key Concepts

### Parent-Child Retrieval

Standard retrieval lấy k chunks rời rạc. Parent-child retrieval:
1. Search và rank chunks
2. Group theo parent document (page_id)
3. Chọn top N parents có chunks relevant nhất
4. Lấy **toàn bộ chunks** từ top parents
5. Include neighbor chunks cho context liên tục

**Result:** Context đầy đủ hơn 10-20x!

### Multi-Stage Pipeline

1. **Query Rewrite** - Optimize query cho search
2. **Retrieval** - Parent-child hierarchical search
3. **Context Refine** - Filter relevant chunks
4. **Answer** - Generate response
5. **Post-Edit** - Polish final answer

---

## 📞 Support

Issues? Check:
1. Logs: `docker-compose logs -f`
2. Debug: `docker-compose run --rm notionrag-chatbot debug`
3. Health: `curl http://localhost:8002/health`

---

**Built with ❤️ using Docker, Ollama, and LangChain**

# Setup environment
cp .env.example .env
# Edit .env and add your NOTION_TOKEN
```

## Usage

### Option 1: Interactive CLI (Recommended)

Best for: Manual embedding, testing, one-time tasks

```bash
python notion_cli.py
```

Features:
- User-friendly menu
- Paste Notion URLs directly
- Multi-page support
- Built-in configuration wizard
- No .env editing required

**Example:**
```
Options:
  1. Embed a single page
  2. Embed multiple pages
  3. View sync status
  4. List synced pages
  5. Configure settings
  6. Exit

Select option (1-6): 1
Enter Notion page URL: https://notion.so/My-Page-abc123...
Max depth: 2
Confirm (y/n): y
Starting embedding...
Done!
```

### Option 2: Automation Script

Best for: Scheduled jobs, CI/CD, batch processing

```bash
# Configure .env first
echo "NOTION_TOKEN=secret_xxx" >> .env
echo "PAGE_ID=abc123def456" >> .env

# Run embedding
python notion_embedder_ollama.py

# Or with arguments
python notion_embedder_ollama.py --page-id abc123 --max-depth 2

# Check status
python notion_embedder_ollama.py --status
```

### Option 3: Database Embedding

Best for: Notion databases (tables, trackers)

```bash
# Configure .env
echo "NOTION_TOKEN=secret_xxx" >> .env
echo "NOTION_DATABASE_ID=abc123def456" >> .env

# Run
python notion_rag.py
```

## Environment Configuration

Create `.env` file:

```bash
# Required
NOTION_TOKEN=secret_xxxxxxxxxxxxx

# For pages (notion_cli.py, notion_embedder_ollama.py)
PAGE_ID=abc123def456
NOTION_WORKSPACE_NAME=My_Content

# For databases (notion_rag.py)
NOTION_DATABASE_ID=xyz789abc123

# Ollama settings (optional)
OLLAMA_BASE_URL=http://localhost:11434
EMBEDDING_MODEL=nomic-embed-text

# ChromaDB (optional)
CHROMA_PERSIST_DIR=./chroma_db
```

### Option 4: Multi-Stage RAG Chatbot

Best for: Advanced RAG with query rewriting, context refinement

**rag_ollama_chatbot.py** provides a sophisticated multi-stage RAG pipeline:
- Query Rewrite: Improves search quality
- Context Refine: Filters relevant information
- Answer Generation: Creates detailed responses
- Post-Edit: Adds citations and improves clarity

**Setup:**

1. Create configuration file `agents.config.yaml` (see example in repo)
2. Prepare text documents in `./data` folder
3. Configure models in YAML

```bash
# Install additional dependency
pip install pyyaml

# Pull required models
ollama pull llama3.2:latest
ollama pull qwen2.5:0.5b  # Fast model for refinement

# Run chatbot
python rag_ollama_chatbot.py
```

**Interactive Usage:**
```bash
$ python rag_ollama_chatbot.py

🤖 Multi-Model Agent RAG (Ollama) sẵn sàng!
Gõ 'exit' để thoát.

Bạn: Ollama là gì?

💬 Trả lời:
Ollama là nền tảng chạy LLM cục bộ, hỗ trợ nhiều models như llama3, qwen, mistral.

📚 Nguồn (chunk_id → file):
  [0] sample.txt

⏱️ Thời gian: 2.34s
────────────────────────────────────────
```

**Configuration:**

Edit `agents.config.yaml` to customize:
- Models for each stage
- Enable/disable stages
- Temperature and generation params
- Chunk sizes and retrieval settings

**Pipeline Stages:**

1. **Query Rewrite** - Rephrases question for better retrieval
2. **Retrieval** - Finds relevant chunks from ChromaDB
3. **Context Refine** - Filters and summarizes chunks
4. **Answer** - Generates response using refined context
5. **Post-Edit** - Adds citations and improves formatting

**Advanced Features:**
- Multi-model architecture (different models for different tasks)
- Query expansion for better retrieval
- Automatic deduplication
- Source tracking with chunk IDs
- Configurable via YAML

### Required Ollama Models

If you use the default `agents.config.yaml` in this repo, pull these models before running:

```bash
ollama pull qwen3:4b
ollama pull gpt-oss:20b
ollama pull nomic-embed-text
```

These model names are referenced in:
- `agents.config.yaml` (stages.query_rewrite/context_refine uses qwen3:4b, answer uses gpt-oss:20b)
- Embeddings: `nomic-embed-text`

## Primary Goal

Mục đích chính của dự án: **Embed nội dung từ Notion vào ChromaDB** rồi **khởi chạy RAG Ollama Chatbot (API FastAPI)** để các client (Discord bot, Streamlit UI, scripts) có thể truy vấn tri thức.

Pipeline tổng quát:
```
Notion Pages/Database -> notion_embedder_ollama.py / notion_cli.py -> ChromaDB vectors
                                                   \
                                                    -> rag_ollama_chatbot.py (multi-stage) -> FastAPI /chat endpoint
```

## Primary Workflow (Step-by-step)

1. Lấy Notion token và page ID / database ID, cập nhật vào `.env`
2. Chạy embedding (CLI tương tác hoặc script tự động)
3. Xác nhận ChromaDB đã có dữ liệu (`ls chroma_db`)
4. Khởi chạy chatbot API (`start_chatbot.py`) 
5. Gửi request tới endpoint `/chat`

### Quick Commands
```bash
# 1. Embed (CLI)
python notion_cli.py
#  or automation
python notion_embedder_ollama.py --page-id <PAGE_ID>

# 2. Start chatbot API (local)
python start_chatbot.py
# FastAPI sẽ chạy trên http://localhost:8002

# 3. Query via curl
curl -X POST http://localhost:8002/chat -H "Content-Type: application/json" -d '{"question":"Ollama là gì?"}'
```

### Response Format
```json
{
  "answer": "...",
  "sources": [
    {"chunk_id": 0, "file": "sample.txt", "score": 0.82}
  ],
  "elapsed_sec": 2.34
}
```

## Docker Usage

### Build Image
```bash
docker build -t notionrag .
```

### Run Chatbot API Only
```bash
docker run --rm --env-file .env -p 8002:8002 \
  -v $(pwd)/chroma_db:/app/chroma_db \
  -v $(pwd)/data:/app/data \
  notionrag
```
FastAPI Health: `http://localhost:8002/health`

### Run with Auto-Embedding (first time)
```bash
# Ensure .env has NOTION_TOKEN and PAGE_ID then:
docker run --rm --env-file .env -e SKIP_EMBED=0 -p 8002:8002 notionrag
```

### Skip Embedding (already embedded)
```bash
docker run --rm --env-file .env -e SKIP_EMBED=1 -p 8002:8002 notionrag
```

### Docker Compose
```yaml
version: '3.8'
services:
  notionrag-chatbot:
    build: .
    ports:
      - "8002:8002"
    env_file:
      - .env
    environment:
      - SKIP_EMBED=1
    volumes:
      - ./chroma_db:/app/chroma_db
      - ./data:/app/data
```

### Test Endpoint
```bash
curl http://localhost:8002/health
curl -X POST http://localhost:8002/chat -H "Content-Type: application/json" -d '{"question":"Giải thích RAG"}'
```

## Tool Comparison

### Embedding Tools

| Feature | CLI | Script | Database |
|---------|-----|--------|----------|
| **File** | notion_cli.py | notion_embedder_ollama.py | notion_rag.py |
| **Best for** | Manual testing | Automation | Databases |
| **Interface** | Interactive menu | Command-line | Command-line |
| **Input** | Paste URL | .env PAGE_ID | .env DATABASE_ID |
| **Multi-page** | Yes | No | Yes (rows) |
| **User-friendly** | 5/5 | 3/5 | 3/5 |

**Recommendation:** Start with `notion_cli.py` for easiest experience.

### Chat Interface

| Feature | rag_ollama_chatbot.py |
|---------|----------------------|
| **Purpose** | RAG chatbot with multi-stage pipeline |
| **Input** | Text files in ./data folder |
| **Interface** | Interactive CLI chat |
| **Features** | Query rewrite, context refine, citations |
| **Config** | agents.config.yaml (YAML) |
| **Best for** | Advanced RAG, multiple models, fine control |

**Use cases:**
- **Embedding tools**: Get Notion content → ChromaDB
- **rag_ollama_chatbot.py**: Chat with any text files (not just Notion)

## Architecture

### Indexing Phase

1. **Load Documents** - Extract from Notion API
2. **Split Text** - Chunk into manageable pieces
3. **Generate Embeddings** - Use Ollama nomic-embed-text
4. **Store Vectors** - Save to ChromaDB
5. **Track Metadata** - Preserve source information

### Query Phase

1. **Encode Question** - Convert to vector
2. **Search ChromaDB** - Find similar chunks
3. **Retrieve Context** - Get relevant documents
4. **Generate Answer** - Use LLM with context
5. **Cite Sources** - Link back to Notion

## Advanced Usage

### Scheduled Sync

**Linux/Mac (cron):**
```bash
# Sync every day at 2 AM
0 2 * * * cd /path/to/NotionRag && python notion_embedder_ollama.py
```

**Windows (Task Scheduler):**
```powershell
# Create scheduled task
$action = New-ScheduledTaskAction -Execute "python" -Argument "notion_embedder_ollama.py" -WorkingDirectory "E:\NotionRag"
$trigger = New-ScheduledTaskTrigger -Daily -At 2am
Register-ScheduledTask -Action $action -Trigger $trigger -TaskName "NotionSync"
```

### Custom Chunk Size

Edit the script:
```python
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,    # Increase for larger chunks
    chunk_overlap=200   # Overlap for context
)
```

### Multiple Workspaces

```bash
# Workspace 1
NOTION_TOKEN=token1 PAGE_ID=page1 NOTION_WORKSPACE_NAME=Workspace1 python notion_embedder_ollama.py

# Workspace 2
NOTION_TOKEN=token2 PAGE_ID=page2 NOTION_WORKSPACE_NAME=Workspace2 python notion_embedder_ollama.py
```

## Troubleshooting

### "Ollama is not running"
```bash
# Start Ollama server
ollama serve

# Check it's running
curl http://localhost:11434
```

### "Could not find page"
**Cause:** Page not shared with integration

**Fix:**
1. Open page in Notion
2. Click "Share" button
3. Add your integration
4. Grant read access

### "ModuleNotFoundError"
```bash
# Install missing dependencies
pip install -r requirements.txt

# Or install individually
pip install notion-client chromadb langchain-ollama python-dotenv
```

### "Port already in use" (Docker)
```bash
# Use different port
docker run --rm --env-file .env -p 8502:8501 notionrag
```

### Docker build fails
```bash
# Clear cache and rebuild
docker build --no-cache -t notionrag .

# Check Docker version
docker --version  # Should be 20.10+
```

## Documentation

- **CLI_README.md** - Quick CLI reference
- **NOTION_CLI_GUIDE.md** - Detailed CLI guide
- **NOTION_EMBEDDER_GUIDE.md** - Script documentation
- **NOTION_RAG_GUIDE.md** - Database embedding guide
- **NOTION_SETUP_GUIDE.md** - Integration setup
- **TOOLS_COMPARISON.md** - Compare all tools

## Requirements

- Python 3.9+
- Ollama with nomic-embed-text model
- Notion integration token
- 2GB+ RAM (for embeddings)
- 500MB+ disk space (for ChromaDB)

## Features

- Local embeddings (no API costs)
- Interactive CLI interface
- Automated batch processing
- Incremental sync support
- Metadata preservation
- Source citation
- Child page support
- Progress tracking
- Comprehensive logging

## Performance

- Embedding speed: ~5 chunks/second
- Typical page: 10-50 chunks
- Large workspace: 5-15 minutes first run
- Incremental updates: <1 minute

## Security

- All processing is local
- No data sent to cloud (except Notion API)
- Tokens stored in .env (never committed)
- ChromaDB stored locally
- HTTPS for Notion API calls

## Roadmap

- [ ] GUI interface
- [ ] Real-time sync
- [ ] Multi-language support
- [ ] Cloud deployment guide
- [ ] API endpoint
- [ ] Notion formula support
- [ ] Database relation handling

## Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## Support

- **Issues:** GitHub Issues
- **Discussions:** GitHub Discussions
- **Documentation:** See `/docs` folder
- **Examples:** See `/examples` folder

## License

This project is licensed under the [MIT License](LICENSE).

## Acknowledgments

- [LangChain](https://github.com/langchain-ai/langchain) - Document processing
- [Ollama](https://ollama.ai) - Local embeddings
- [ChromaDB](https://www.trychroma.com/) - Vector storage
- [Notion API](https://developers.notion.com/) - Content access
- [Streamlit](https://streamlit.io/) - UI framework

## Credits

Originally created by [@unnikked](https://github.com/unnikked)
Updated and enhanced with Ollama support - November 2025

## Changelog

### v2.0 (Nov 2025)
- Added Ollama embedding support (no OpenAI needed)
- Created interactive CLI tool
- Updated to modern LangChain imports
- Fixed Docker build issues
- Added comprehensive documentation
- Added multiple tool options
- Improved error handling

### v1.0 (Original)
- Initial release with OpenAI embeddings
- Streamlit QA interface
- Basic Docker support

---

**Status:** Production ready
**Last updated:** November 17, 2025
**Maintained:** Yes