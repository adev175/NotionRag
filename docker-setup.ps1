# Build and Run NotionRag Docker Container
# Quick start script for Windows PowerShell

$ErrorActionPreference = "Stop"

# Colors
function Write-Color {
    param($Text, $Color = "White")
    Write-Host $Text -ForegroundColor $Color
}

Write-Color "=" "Cyan" -NoNewline
Write-Color ("=" * 69) "Cyan"
Write-Color "  NotionRag Docker Setup" "Green"
Write-Color "=" "Cyan" -NoNewline
Write-Color ("=" * 69) "Cyan"
Write-Host ""

# Check Docker
Write-Color "[1/5] Checking Docker..." "Yellow"
try {
    docker --version | Out-Null
    Write-Color "      ✓ Docker installed" "Green"
} catch {
    Write-Color "      ✗ Docker not found!" "Red"
    Write-Color "      Please install Docker Desktop: https://www.docker.com/products/docker-desktop" "Yellow"
    exit 1
}

# Check docker-compose
try {
    docker-compose --version | Out-Null
    Write-Color "      ✓ Docker Compose installed" "Green"
} catch {
    Write-Color "      ✗ Docker Compose not found!" "Red"
    exit 1
}

# Check .env file
Write-Color "[2/5] Checking environment configuration..." "Yellow"
if (Test-Path ".env") {
    Write-Color "      ✓ .env file found" "Green"
    
    # Check required variables
    $envContent = Get-Content .env -Raw
    $requiredVars = @("NOTION_TOKEN", "PAGE_ID")
    $missing = @()
    
    foreach ($var in $requiredVars) {
        if ($envContent -notmatch "$var=.+") {
            $missing += $var
        }
    }
    
    if ($missing.Count -gt 0) {
        Write-Color "      ⚠ Missing variables: $($missing -join ', ')" "Yellow"
        Write-Color "      Please edit .env file and add:" "Yellow"
        foreach ($var in $missing) {
            Write-Color "        $var=your_value_here" "Cyan"
        }
    } else {
        Write-Color "      ✓ Required variables configured" "Green"
    }
} else {
    Write-Color "      ⚠ .env file not found" "Yellow"
    Write-Color "      Creating from template..." "Yellow"
    
    if (Test-Path ".env.docker") {
        Copy-Item .env.docker .env
        Write-Color "      ✓ Created .env from template" "Green"
        Write-Color "      📝 Please edit .env and add your NOTION_TOKEN and PAGE_ID" "Cyan"
        notepad .env
        exit 0
    } else {
        Write-Color "      ✗ Template .env.docker not found!" "Red"
        exit 1
    }
}

# Check Ollama Server
Write-Color "[3/5] Checking Ollama server..." "Yellow"
Write-Color "      ℹ Ollama must run on a separate server" "Cyan"
Write-Color "      Make sure OLLAMA_BASE_URL in .env is correct" "Cyan"

$ollamaUrl = "http://localhost:11434"
try {
    $response = Invoke-WebRequest -Uri "$ollamaUrl/api/tags" -Method GET -TimeoutSec 2 -ErrorAction Stop
    Write-Color "      ✓ Ollama reachable at $ollamaUrl" "Green"
    Write-Color "      Remember to update OLLAMA_BASE_URL in .env if different" "Yellow"
} catch {
    Write-Color "      ⚠ Cannot reach Ollama at $ollamaUrl" "Yellow"
    Write-Color "      This is OK if your Ollama server is on a different host" "Cyan"
    Write-Color "      Update OLLAMA_BASE_URL in .env file" "Cyan"
}

# Build Docker image
Write-Color "[4/5] Building Docker image..." "Yellow"
Write-Color "      This may take a few minutes on first run..." "Cyan"

docker-compose build

if ($LASTEXITCODE -eq 0) {
    Write-Color "      ✓ Docker image built successfully" "Green"
} else {
    Write-Color "      ✗ Build failed!" "Red"
    exit 1
}

# Ask what to do
Write-Color "[5/5] What would you like to do?" "Yellow"
Write-Host ""
Write-Color "  1. Start chatbot (default)" "Cyan"
Write-Color "  2. Run embedder (sync Notion data)" "Cyan"
Write-Color "  3. Run tests" "Cyan"
Write-Color "  4. Debug mode" "Cyan"
Write-Color "  5. Exit" "Cyan"
Write-Host ""

$choice = Read-Host "Enter choice (1-5)"

switch ($choice) {
    "1" {
        Write-Color "`n🚀 Starting chatbot..." "Green"
        Write-Color "   API will be available at: http://localhost:8002" "Cyan"
        Write-Color "   Press Ctrl+C to stop`n" "Yellow"
        docker-compose up notionrag-chatbot
    }
    "2" {
        Write-Color "`n📦 Running embedder..." "Green"
        docker-compose run --rm notionrag-chatbot embedder
    }
    "3" {
        Write-Color "`n🧪 Running tests..." "Green"
        docker-compose run --rm notionrag-chatbot test
    }
    "4" {
        Write-Color "`n🔍 Debug mode..." "Green"
        docker-compose run --rm notionrag-chatbot debug
    }
    default {
        Write-Color "`nExiting..." "Yellow"
        exit 0
    }
}

Write-Host ""
Write-Color "=" "Cyan" -NoNewline
Write-Color ("=" * 69) "Cyan"
Write-Color "  Setup Complete!" "Green"
Write-Color "=" "Cyan" -NoNewline
Write-Color ("=" * 69) "Cyan"
Write-Host ""

Write-Color "📚 Next steps:" "Cyan"
Write-Color "   • View logs: docker-compose logs -f" "White"
Write-Color "   • Stop: docker-compose down" "White"
Write-Color "   • Shell access: docker-compose run --rm notionrag-chatbot shell" "White"
Write-Color "   • Read guide: cat DOCKER_GUIDE.md" "White"
Write-Host ""
