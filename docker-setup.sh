#!/bin/bash
# Build and Run NotionRag Docker Container
# Quick start script for Linux/Mac

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

echo -e "${CYAN}======================================================================${NC}"
echo -e "${GREEN}  NotionRag Docker Setup${NC}"
echo -e "${CYAN}======================================================================${NC}"
echo ""

# Check Docker
echo -e "${YELLOW}[1/5] Checking Docker...${NC}"
if command -v docker &> /dev/null; then
    echo -e "${GREEN}      ✓ Docker installed$(docker --version)${NC}"
else
    echo -e "${RED}      ✗ Docker not found!${NC}"
    echo -e "${YELLOW}      Please install Docker: https://docs.docker.com/get-docker/${NC}"
    exit 1
fi

# Check docker-compose
if command -v docker-compose &> /dev/null; then
    echo -e "${GREEN}      ✓ Docker Compose installed${NC}"
else
    echo -e "${RED}      ✗ Docker Compose not found!${NC}"
    exit 1
fi

# Check .env file
echo -e "${YELLOW}[2/5] Checking environment configuration...${NC}"
if [ -f ".env" ]; then
    echo -e "${GREEN}      ✓ .env file found${NC}"
    
    # Check required variables
    if grep -q "NOTION_TOKEN=.\+" .env && grep -q "PAGE_ID=.\+" .env; then
        echo -e "${GREEN}      ✓ Required variables configured${NC}"
    else
        echo -e "${YELLOW}      ⚠ Missing NOTION_TOKEN or PAGE_ID${NC}"
        echo -e "${YELLOW}      Please edit .env file${NC}"
    fi
else
    echo -e "${YELLOW}      ⚠ .env file not found${NC}"
    echo -e "${YELLOW}      Creating from template...${NC}"
    
    if [ -f ".env.docker" ]; then
        cp .env.docker .env
        echo -e "${GREEN}      ✓ Created .env from template${NC}"
        echo -e "${CYAN}      📝 Please edit .env and add your NOTION_TOKEN and PAGE_ID${NC}"
        ${EDITOR:-nano} .env
        exit 0
    else
        echo -e "${RED}      ✗ Template .env.docker not found!${NC}"
        exit 1
    fi
fi

# Check Ollama Server
echo -e "${YELLOW}[3/5] Checking Ollama server...${NC}"
echo -e "${CYAN}      ℹ Ollama must run on a separate server${NC}"
echo -e "${CYAN}      Make sure OLLAMA_BASE_URL in .env is correct${NC}"

ollama_url="http://localhost:11434"
if curl -s "$ollama_url/api/tags" > /dev/null 2>&1; then
    echo -e "${GREEN}      ✓ Ollama reachable at $ollama_url${NC}"
    echo -e "${YELLOW}      Remember to update OLLAMA_BASE_URL in .env if different${NC}"
else
    echo -e "${YELLOW}      ⚠ Cannot reach Ollama at $ollama_url${NC}"
    echo -e "${CYAN}      This is OK if your Ollama server is on a different host${NC}"
    echo -e "${CYAN}      Update OLLAMA_BASE_URL in .env file${NC}"
fi

# Build Docker image
echo -e "${YELLOW}[4/5] Building Docker image...${NC}"
echo -e "${CYAN}      This may take a few minutes on first run...${NC}"

docker-compose build

if [ $? -eq 0 ]; then
    echo -e "${GREEN}      ✓ Docker image built successfully${NC}"
else
    echo -e "${RED}      ✗ Build failed!${NC}"
    exit 1
fi

# Ask what to do
echo -e "${YELLOW}[5/5] What would you like to do?${NC}"
echo ""
echo -e "${CYAN}  1. Start chatbot (default)${NC}"
echo -e "${CYAN}  2. Run embedder (sync Notion data)${NC}"
echo -e "${CYAN}  3. Run tests${NC}"
echo -e "${CYAN}  4. Debug mode${NC}"
echo -e "${CYAN}  5. Exit${NC}"
echo ""

read -p "Enter choice (1-5): " choice

case $choice in
    1|"")
        echo -e "\n${GREEN}🚀 Starting chatbot...${NC}"
        echo -e "${CYAN}   API will be available at: http://localhost:8002${NC}"
        echo -e "${YELLOW}   Press Ctrl+C to stop${NC}\n"
        docker-compose up notionrag-chatbot
        ;;
    2)
        echo -e "\n${GREEN}📦 Running embedder...${NC}"
        docker-compose run --rm notionrag-chatbot embedder
        ;;
    3)
        echo -e "\n${GREEN}🧪 Running tests...${NC}"
        docker-compose run --rm notionrag-chatbot test
        ;;
    4)
        echo -e "\n${GREEN}🔍 Debug mode...${NC}"
        docker-compose run --rm notionrag-chatbot debug
        ;;
    5)
        echo -e "\n${YELLOW}Exiting...${NC}"
        exit 0
        ;;
    *)
        echo -e "\n${RED}Invalid choice${NC}"
        exit 1
        ;;
esac

echo ""
echo -e "${CYAN}======================================================================${NC}"
echo -e "${GREEN}  Setup Complete!${NC}"
echo -e "${CYAN}======================================================================${NC}"
echo ""

echo -e "${CYAN}📚 Next steps:${NC}"
echo -e "   • View logs: ${NC}docker-compose logs -f"
echo -e "   • Stop: ${NC}docker-compose down"
echo -e "   • Shell access: ${NC}docker-compose run --rm notionrag-chatbot shell"
echo -e "   • Read guide: ${NC}cat DOCKER_GUIDE.md"
echo ""
