#!/bin/bash
# Docker Entrypoint Script for NotionRag
# Supports multiple run modes: chatbot, embedder, cli, shell

set -e

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

echo -e "${CYAN}================================================${NC}"
echo -e "${CYAN}  NotionRag Docker Container${NC}"
echo -e "${CYAN}  Mode: $1${NC}"
echo -e "${CYAN}================================================${NC}"

# Function to check Ollama connectivity
check_ollama() {
    echo -e "${YELLOW}[1/3] Checking Ollama server...${NC}"
    
    max_retries=10
    retry_count=0
    
    while [ $retry_count -lt $max_retries ]; do
        if curl -s "${OLLAMA_BASE_URL}/api/tags" > /dev/null 2>&1; then
            echo -e "${GREEN}✓ Ollama server reachable at ${OLLAMA_BASE_URL}${NC}"
            return 0
        fi
        
        retry_count=$((retry_count + 1))
        echo -e "${YELLOW}  Retry ${retry_count}/${max_retries}...${NC}"
        sleep 2
    done
    
    echo -e "${RED}✗ Cannot reach Ollama server at ${OLLAMA_BASE_URL}${NC}"
    echo -e "${YELLOW}  Make sure your Ollama server is running${NC}"
    echo -e "${YELLOW}  Check OLLAMA_BASE_URL in .env file${NC}"
    return 1
}

# Function to check if vector database exists
check_vectordb() {
    echo -e "${YELLOW}[2/3] Checking vector database...${NC}"
    
    if [ -d "${CHROMA_PERSIST_DIR}" ] && [ "$(ls -A ${CHROMA_PERSIST_DIR})" ]; then
        # Count vectors
        vector_count=$(python -c "
import chromadb
try:
    client = chromadb.PersistentClient(path='${CHROMA_PERSIST_DIR}')
    collections = client.list_collections()
    total = sum(c.count() for c in collections)
    print(total)
except:
    print(0)
" 2>/dev/null || echo "0")
        
        if [ "$vector_count" -gt 0 ]; then
            echo -e "${GREEN}✓ Vector database found: ${vector_count} vectors${NC}"
            return 0
        else
            echo -e "${YELLOW}⚠ Vector database is empty${NC}"
            return 1
        fi
    else
        echo -e "${YELLOW}⚠ No vector database found${NC}"
        return 1
    fi
}

# Function to show startup info
show_info() {
    echo -e "\n${CYAN}Configuration:${NC}"
    echo -e "  ${GREEN}•${NC} Ollama URL: ${OLLAMA_BASE_URL}"
    echo -e "  ${GREEN}•${NC} Embedding Model: ${EMBEDDING_MODEL}"
    echo -e "  ${GREEN}•${NC} ChromaDB Path: ${CHROMA_PERSIST_DIR}"
    echo -e "  ${GREEN}•${NC} Config File: ${AGENTS_CONFIG}"
    echo -e "  ${GREEN}•${NC} Parent-Child Retrieval: $(grep -A1 'parent_child:' ${AGENTS_CONFIG} | grep 'enabled:' | awk '{print $2}')"
}

# Main execution based on mode
MODE=${1:-chatbot}

case "$MODE" in
    chatbot)
        echo -e "${GREEN}[3/3] Starting RAG Chatbot...${NC}"
        
        # Check prerequisites
        if ! check_ollama; then
            echo -e "${RED}Exiting due to Ollama connection failure${NC}"
            exit 1
        fi
        
        check_vectordb || echo -e "${YELLOW}  Run embedder first to populate database${NC}"
        
        show_info
        
        echo -e "\n${CYAN}Starting chatbot server on port ${CHATBOT_PORT}...${NC}"
        echo -e "${CYAN}API will be available at: http://localhost:${CHATBOT_PORT}${NC}\n"
        
        # Start the chatbot
        exec python rag_ollama_chatbot.py
        ;;
    
    embedder)
        echo -e "${GREEN}[3/3] Starting Notion Embedder...${NC}"
        
        # Check prerequisites
        if ! check_ollama; then
            echo -e "${RED}Exiting due to Ollama connection failure${NC}"
            exit 1
        fi
        
        # Check if PAGE_ID is set
        if [ -z "$PAGE_ID" ]; then
            echo -e "${RED}✗ PAGE_ID environment variable not set${NC}"
            echo -e "${YELLOW}  Set it in docker-compose.yml or .env file${NC}"
            exit 1
        fi
        
        show_info
        
        echo -e "\n${CYAN}Starting embedder for page: ${PAGE_ID}${NC}\n"
        
        # Run embedder
        exec python notion_embedder_ollama.py --page-id "$PAGE_ID"
        ;;
    
    cli)
        echo -e "${GREEN}[3/3] Starting Notion CLI...${NC}"
        
        check_ollama || echo -e "${YELLOW}  Some features may not work without Ollama${NC}"
        
        show_info
        
        echo -e "\n${CYAN}Starting interactive CLI...${NC}\n"
        
        # Start CLI
        exec python notion_cli.py
        ;;
    
    test)
        echo -e "${GREEN}[3/3] Running Tests...${NC}"
        
        check_ollama || exit 1
        check_vectordb || echo -e "${YELLOW}  Warning: No vector database found${NC}"
        
        echo -e "\n${CYAN}Running parent-child retrieval tests...${NC}\n"
        
        # Run test
        exec python test_parent_child.py
        ;;
    
    debug)
        echo -e "${GREEN}[3/3] Debug Mode...${NC}"
        
        show_info
        
        echo -e "\n${CYAN}Checking ChromaDB collections...${NC}\n"
        
        # Run debug script
        python debug_chroma.py
        
        echo -e "\n${CYAN}Checking Notion connection...${NC}\n"
        
        python check_notion.py
        
        echo -e "\n${GREEN}Debug complete. Starting shell...${NC}\n"
        exec /bin/bash
        ;;
    
    shell|bash)
        echo -e "${GREEN}[3/3] Starting Shell...${NC}"
        show_info
        echo ""
        exec /bin/bash
        ;;
    
    *)
        echo -e "${RED}Unknown mode: $MODE${NC}"
        echo -e "${YELLOW}Available modes:${NC}"
        echo -e "  ${GREEN}chatbot${NC}  - Start RAG chatbot server (default)"
        echo -e "  ${GREEN}embedder${NC} - Run Notion embedder"
        echo -e "  ${GREEN}cli${NC}      - Start interactive CLI"
        echo -e "  ${GREEN}test${NC}     - Run retrieval tests"
        echo -e "  ${GREEN}debug${NC}    - Debug mode (check connections)"
        echo -e "  ${GREEN}shell${NC}    - Start bash shell"
        exit 1
        ;;
esac
