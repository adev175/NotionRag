"""
Notion CLI - Interactive Embedder
Simple command-line tool to embed Notion pages into ChromaDB
"""

import os
import sys
import re
from pathlib import Path
from dotenv import load_dotenv

# Load environment
load_dotenv()

def print_banner():
    """Print welcome banner"""
    print("\n" + "=" * 60)
    print("   Notion to ChromaDB Embedder - Interactive CLI")
    print("=" * 60 + "\n")

def print_menu():
    """Print main menu"""
    print("\nOptions:")
    print("  1. Embed a single page")
    print("  2. Embed multiple pages")
    print("  3. Test Notion connection")
    print("  4. View sync status")
    print("  5. List synced pages")
    print("  6. Configure settings")
    print("  7. Exit")
    print()

def extract_page_id(url_or_id: str) -> str:
    """Extract page ID from Notion URL or raw ID"""
    url_or_id = url_or_id.strip()
    
    # Match UUID with dashes: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
    match = re.search(r'([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})', url_or_id)
    if match:
        return match.group(1)
    
    # Match 32 hex characters (no dashes) - common in Notion URLs
    match = re.search(r'([0-9a-fA-F]{32})', url_or_id)
    if match:
        return match.group(1)
    
    # If it looks like a clean ID already
    clean = re.sub(r'[^0-9a-fA-F-]', '', url_or_id)
    if re.match(r'^[0-9a-fA-F]{32}$', clean):
        return clean
    if re.match(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$', clean):
        return clean
    
    return None

def check_env_config():
    """Check if environment is configured"""
    token = os.getenv("NOTION_TOKEN")
    
    if not token:
        print("⚠ NOTION_TOKEN not configured!")
        print("\nPlease set up your .env file:")
        print("  1. Copy .env.example to .env")
        print("  2. Get token from: https://www.notion.so/my-integrations")
        print("  3. Add: NOTION_TOKEN=your_token_here")
        return False
    
    return True

def test_notion_connection():
    """Test Notion API connection with a page"""
    try:
        from notion_client import Client
        
        token = os.getenv("NOTION_TOKEN")
        page_id = os.getenv("PAGE_ID")
        
        if not token:
            return False, "NOTION_TOKEN not set"
        
        if not page_id:
            return True, "Token OK (no default page set)"
        
        notion = Client(auth=token)
        page = notion.pages.retrieve(page_id=page_id)
        return True, "Connection OK"
        
    except Exception as e:
        error_msg = str(e)
        if "Could not find page" in error_msg or "404" in error_msg:
            return False, "Page not shared with integration"
        return False, f"Connection failed: {error_msg}"

def check_ollama():
    """Check if Ollama is running"""
    try:
        import requests
        response = requests.get("http://localhost:11434", timeout=3)
        return True
    except:
        print("⚠ Ollama is not running!")
        print("  Please start it: ollama serve")
        return False

def embed_single_page():
    """Embed a single Notion page"""
    print("\n" + "-" * 60)
    print("Embed Single Page")
    print("-" * 60)
    
    url_or_id = input("\nEnter Notion page URL or ID: ").strip()
    
    if not url_or_id:
        print("❌ No input provided")
        return
    
    page_id = extract_page_id(url_or_id)
    
    if not page_id:
        print(f"❌ Could not extract page ID from: {url_or_id}")
        print("\nExpected formats:")
        print("  - https://notion.so/Page-Name-abc123def456...")
        print("  - abc123def456...")
        return
    
    print(f"\n✓ Page ID: {page_id}")
    
    # Ask for max depth
    depth_input = input("Max depth for child pages (default 3): ").strip()
    max_depth = int(depth_input) if depth_input.isdigit() else 3
    
    # Confirm
    confirm = input(f"\nEmbed this page with max depth {max_depth}? (y/n): ").strip().lower()
    
    if confirm != 'y':
        print("Cancelled")
        return
    
    # Run embedder
    print("\n" + "=" * 60)
    print("Starting embedding process...")
    print("=" * 60 + "\n")
    
    cmd = f'python notion_embedder_ollama.py --page-id {page_id} --max-depth {max_depth}'
    os.system(cmd)

def embed_multiple_pages():
    """Embed multiple Notion pages"""
    print("\n" + "-" * 60)
    print("Embed Multiple Pages")
    print("-" * 60)
    
    print("\nEnter Notion page URLs or IDs (one per line)")
    print("Press Enter twice when done:")
    print()
    
    lines = []
    while True:
        line = input().strip()
        if not line:
            if lines:
                break
            else:
                continue
        lines.append(line)
    
    if not lines:
        print("❌ No pages provided")
        return
    
    # Extract page IDs
    page_ids = []
    for line in lines:
        page_id = extract_page_id(line)
        if page_id:
            page_ids.append(page_id)
            print(f"✓ {page_id}")
        else:
            print(f"⚠ Could not extract ID from: {line}")
    
    if not page_ids:
        print("❌ No valid page IDs found")
        return
    
    print(f"\nFound {len(page_ids)} valid page(s)")
    
    # Ask for max depth
    depth_input = input("Max depth for child pages (default 3): ").strip()
    max_depth = int(depth_input) if depth_input.isdigit() else 3
    
    # Confirm
    confirm = input(f"\nEmbed {len(page_ids)} page(s) with max depth {max_depth}? (y/n): ").strip().lower()
    
    if confirm != 'y':
        print("Cancelled")
        return
    
    # Run embedder for each page
    print("\n" + "=" * 60)
    print("Starting embedding process...")
    print("=" * 60 + "\n")
    
    for i, page_id in enumerate(page_ids, 1):
        print(f"\n[{i}/{len(page_ids)}] Processing {page_id}...")
        cmd = f'python notion_embedder_ollama.py --page-id {page_id} --max-depth {max_depth}'
        os.system(cmd)

def test_connection_menu():
    """Test Notion API connection"""
    print("\n" + "-" * 60)
    print("Test Notion Connection")
    print("-" * 60)
    
    # Test default page
    success, message = test_notion_connection()
    
    print(f"\n📋 Default page test: ", end="")
    if success:
        print(f"✅ {message}")
    else:
        print(f"❌ {message}")
        if "not shared" in message.lower():
            print("\n⚠️  HOW TO FIX:")
            print("   1. Go to https://www.notion.so/my-integrations")
            print("   2. Find your integration")
            print("   3. Open your Notion page")
            print("   4. Click 'Share' button (top-right)")
            print("   5. Type your integration name and select it")
            print("   6. Click 'Invite' to grant access")
    
    # Allow testing custom page
    print("\nTest another page? (Enter page URL or ID, or press Enter to skip):")
    custom_input = input().strip()
    
    if custom_input:
        from notion_client import Client
        
        page_id = extract_page_id(custom_input)
        if not page_id:
            print("❌ Invalid page ID format")
        else:
            print(f"\n🔍 Testing page: {page_id}")
            try:
                token = os.getenv("NOTION_TOKEN")
                notion = Client(auth=token)
                page = notion.pages.retrieve(page_id=page_id)
                print("✅ SUCCESS! Page is accessible")
                
                # Show page properties
                props = page.get('properties', {})
                if props:
                    print("\n📄 Page properties:")
                    for key in props:
                        print(f"   - {key}: {props[key].get('type')}")
            except Exception as e:
                print(f"❌ FAILED: {e}")
                if "Could not find" in str(e):
                    print("\n⚠️  This page is NOT shared with your integration!")
    
    input("\nPress Enter to continue...")

def view_status():
    """View sync status"""
    print("\n" + "-" * 60)
    print("Sync Status")
    print("-" * 60 + "\n")
    
    os.system('python notion_embedder_ollama.py --status')
    
    input("\nPress Enter to continue...")

def list_pages():
    """List synced pages"""
    print("\n" + "-" * 60)
    print("Synced Pages")
    print("-" * 60 + "\n")
    
    os.system('python notion_embedder_ollama.py --list-pages')
    
    input("\nPress Enter to continue...")

def configure_settings():
    """Configure settings interactively"""
    print("\n" + "-" * 60)
    print("Configure Settings")
    print("-" * 60)
    
    env_file = Path(".env")
    
    # Read current .env
    current_config = {}
    if env_file.exists():
        with open(env_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if '=' in line and not line.startswith('#'):
                    key, value = line.split('=', 1)
                    current_config[key.strip()] = value.strip()
    
    print("\nCurrent configuration:")
    print(f"  NOTION_TOKEN: {'*' * 20 if current_config.get('NOTION_TOKEN') else '(not set)'}")
    print(f"  PAGE_ID: {current_config.get('PAGE_ID', '(not set)')}")
    print(f"  WORKSPACE_NAME: {current_config.get('NOTION_WORKSPACE_NAME', 'Notion_Content')}")
    print(f"  CHROMA_PATH: {current_config.get('CHROMA_PERSIST_DIR', './chroma_db')}")
    
    print("\nWhat would you like to configure?")
    print("  1. NOTION_TOKEN")
    print("  2. Default PAGE_ID")
    print("  3. Workspace name")
    print("  4. ChromaDB path")
    print("  5. Back to main menu")
    
    choice = input("\nChoice: ").strip()
    
    if choice == '1':
        print("\nGet your token from: https://www.notion.so/my-integrations")
        token = input("Enter NOTION_TOKEN: ").strip()
        if token:
            current_config['NOTION_TOKEN'] = token
            print("✓ Token updated")
    
    elif choice == '2':
        page_id = input("Enter default PAGE_ID: ").strip()
        extracted = extract_page_id(page_id)
        if extracted:
            current_config['PAGE_ID'] = extracted
            print(f"✓ PAGE_ID updated: {extracted}")
        else:
            print("❌ Invalid page ID")
    
    elif choice == '3':
        name = input("Enter workspace name: ").strip()
        if name:
            current_config['NOTION_WORKSPACE_NAME'] = name
            print("✓ Workspace name updated")
    
    elif choice == '4':
        path = input("Enter ChromaDB path: ").strip()
        if path:
            current_config['CHROMA_PERSIST_DIR'] = path
            print("✓ ChromaDB path updated")
    
    elif choice == '5':
        return
    
    # Save .env
    if choice in ['1', '2', '3', '4']:
        with open(env_file, 'w', encoding='utf-8') as f:
            f.write("# Notion API Configuration\n")
            f.write(f"NOTION_TOKEN={current_config.get('NOTION_TOKEN', '')}\n")
            f.write(f"PAGE_ID={current_config.get('PAGE_ID', '')}\n\n")
            f.write("# Workspace Configuration\n")
            f.write(f"NOTION_WORKSPACE_NAME={current_config.get('NOTION_WORKSPACE_NAME', 'Notion_Content')}\n\n")
            f.write("# ChromaDB Configuration\n")
            f.write(f"CHROMA_PERSIST_DIR={current_config.get('CHROMA_PERSIST_DIR', './chroma_db')}\n\n")
            f.write("# Ollama Configuration\n")
            f.write(f"OLLAMA_BASE_URL={current_config.get('OLLAMA_BASE_URL', 'http://localhost:11434')}\n")
            f.write(f"EMBEDDING_MODEL={current_config.get('EMBEDDING_MODEL', 'nomic-embed-text')}\n")
        
        print("\n✓ Configuration saved to .env")
    
    input("\nPress Enter to continue...")

def main():
    """Main CLI loop"""
    print_banner()
    
    # Pre-flight checks
    print("Checking environment...")
    
    if not check_env_config():
        print("\nWould you like to configure now? (y/n): ", end='')
        if input().strip().lower() == 'y':
            configure_settings()
        else:
            print("\nPlease configure .env before continuing")
            sys.exit(1)
    
    if not check_ollama():
        print("\nPlease start Ollama before continuing")
        sys.exit(1)
    
    print("✓ Environment OK\n")
    
    # Main loop
    while True:
        print_menu()
        choice = input("Select option (1-7): ").strip()
        
        if choice == '1':
            embed_single_page()
        
        elif choice == '2':
            embed_multiple_pages()
        
        elif choice == '3':
            test_connection_menu()
        
        elif choice == '4':
            view_status()
        
        elif choice == '5':
            list_pages()
        
        elif choice == '6':
            configure_settings()
        
        elif choice == '7':
            print("\nGoodbye!")
            break
        
        else:
            print("❌ Invalid choice. Please select 1-7")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInterrupted. Goodbye!")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
