"""
Notion Embedding Script with Ollama
Embeds data from Notion API into ChromaDB using Ollama embeddings
Supports incremental updates and monitoring
"""

import os
import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# Third-party imports
from notion_client import Client
import chromadb
from chromadb.config import Settings

# LangChain imports
from langchain.text_splitter import RecursiveCharacterTextSplitter
try:
    from langchain_ollama import OllamaEmbeddings
except ImportError:
    from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import Chroma

# Load environment variables
load_dotenv()

# Configuration
NOTION_TOKEN = os.getenv("NOTION_TOKEN")
PAGE_ID = os.getenv("PAGE_ID")  # Root page ID to start extraction
WORKSPACE_NAME = os.getenv("NOTION_WORKSPACE_NAME", "Notion_Content")
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('notion_embedding.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class NotionOllamaEmbedder:
    """Extract content from Notion and embed into ChromaDB using Ollama"""
    
    def __init__(self):
        if not NOTION_TOKEN:
            raise ValueError("NOTION_TOKEN not found in environment variables")
        
        self.notion = Client(auth=NOTION_TOKEN)
        
        # Initialize text splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
            separators=["\n\n", "\n", ". ", ", ", " ", ""],
            keep_separator=True
        )
        
        # Initialize Ollama embeddings
        logger.info(f"Initializing Ollama embeddings with model: {EMBEDDING_MODEL}")
        self.embeddings = OllamaEmbeddings(
            base_url=OLLAMA_BASE_URL,
            model=EMBEDDING_MODEL
        )
        
        # Initialize ChromaDB
        self.chroma_client = chromadb.PersistentClient(
            path=CHROMA_PERSIST_DIR,
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True
            )
        )
        
        # Metadata tracking
        self.metadata_file = Path("notion_sync_metadata.json")
        self.sync_metadata = self._load_sync_metadata()
        
        # Statistics
        self.stats = {
            "pages_processed": 0,
            "chunks_created": 0,
            "chunks_embedded": 0,
            "errors": 0,
            "start_time": None,
            "end_time": None
        }
    
    def _load_sync_metadata(self) -> Dict:
        """Load last sync metadata"""
        if self.metadata_file.exists():
            with open(self.metadata_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {
            "last_sync": None,
            "pages_synced": {},
            "total_chunks": 0,
            "workspace_name": WORKSPACE_NAME
        }
    
    def _save_sync_metadata(self):
        """Save sync metadata"""
        self.sync_metadata["last_sync"] = datetime.now().isoformat()
        with open(self.metadata_file, 'w', encoding='utf-8') as f:
            json.dump(self.sync_metadata, f, ensure_ascii=False, indent=2)
        logger.info(f"Sync metadata saved to {self.metadata_file}")
    
    def extract_rich_text(self, rich_text_array: List[Dict]) -> str:
        """Extract plain text from Notion rich text"""
        if not rich_text_array:
            return ""
        return "".join([text.get("plain_text", "") for text in rich_text_array])
    
    def get_all_blocks(self, page_id: str) -> List[Dict]:
        """Get all blocks from a page with pagination"""
        all_blocks = []
        has_more = True
        start_cursor = None
        
        try:
            while has_more:
                response = self.notion.blocks.children.list(
                    block_id=page_id,
                    start_cursor=start_cursor,
                    page_size=100
                )
                all_blocks.extend(response["results"])
                has_more = response["has_more"]
                start_cursor = response.get("next_cursor")
        except Exception as e:
            logger.error(f"Error getting blocks from {page_id}: {e}")
            self.stats["errors"] += 1
            return []
        
        return all_blocks
    
    def extract_text_from_blocks(self, blocks: List[Dict], page_title: str = "") -> str:
        """Extract text content from blocks"""
        texts = []
        
        for block in blocks:
            block_type = block["type"]
            
            try:
                # Handle headings
                if block_type in ["heading_1", "heading_2", "heading_3"]:
                    heading_text = self.extract_rich_text(block.get(block_type, {}).get("rich_text", []))
                    if heading_text:
                        level = int(block_type[-1])
                        texts.append(f"\n{'#' * level} {heading_text}\n")
                
                # Handle text blocks
                elif block_type in ["paragraph", "bulleted_list_item", "numbered_list_item", "to_do", "toggle", "quote"]:
                    text_content = self.extract_rich_text(block.get(block_type, {}).get("rich_text", []))
                    if text_content:
                        if "list" in block_type:
                            texts.append(f"- {text_content}")
                        elif block_type == "quote":
                            texts.append(f"> {text_content}")
                        else:
                            texts.append(text_content)
                
                # Handle code blocks
                elif block_type == "code":
                    code_data = block.get("code", {})
                    code_text = self.extract_rich_text(code_data.get("rich_text", []))
                    language = code_data.get("language", "")
                    if code_text:
                        texts.append(f"\n```{language}\n{code_text}\n```\n")
                
                # Handle callouts
                elif block_type == "callout":
                    callout_text = self.extract_rich_text(block.get("callout", {}).get("rich_text", []))
                    if callout_text:
                        texts.append(f"\nCallout: {callout_text}\n")
                
                # Handle dividers
                elif block_type == "divider":
                    texts.append("\n---\n")
                
            except Exception as e:
                logger.warning(f"Error extracting block type {block_type}: {e}")
                continue
        
        return "\n".join(texts)
    
    def get_page_title(self, page_id: str) -> str:
        """Get page title"""
        try:
            page = self.notion.pages.retrieve(page_id=page_id)
            
            # Try to get title from properties
            properties = page.get("properties", {})
            
            # Common title property names
            for prop_name in ["title", "Title", "Name", "name"]:
                if prop_name in properties:
                    title_data = properties[prop_name]
                    if title_data.get("type") == "title":
                        title_array = title_data.get("title", [])
                        if title_array:
                            return self.extract_rich_text(title_array)
            
            # Fallback to page ID
            return f"Page_{page_id[:8]}"
            
        except Exception as e:
            logger.error(f"Error getting page title for {page_id}: {e}")
            self.stats["errors"] += 1
            return f"Page_{page_id[:8]}"
    
    def get_page_url(self, page_id: str) -> str:
        """Get Notion page URL"""
        # Remove hyphens from page_id for URL
        clean_id = page_id.replace("-", "")
        return f"https://www.notion.so/{clean_id}"
    
    def get_child_pages(self, page_id: str) -> List[str]:
        """Get child page IDs"""
        child_pages = []
        
        try:
            # Search for child pages
            response = self.notion.blocks.children.list(block_id=page_id)
            
            for block in response.get("results", []):
                if block.get("type") == "child_page":
                    child_pages.append(block["id"])
        except Exception as e:
            logger.error(f"Error getting child pages for {page_id}: {e}")
            self.stats["errors"] += 1
        
        return child_pages
    
    def extract_page_content(self, page_id: str, depth: int = 0, max_depth: int = 3) -> List[Dict]:
        """Extract content from a page and its children recursively"""
        if depth > max_depth:
            return []
        
        logger.info(f"{'  ' * depth}Extracting page: {page_id}")
        
        documents = []
        
        try:
            # Get page title
            page_title = self.get_page_title(page_id)
            page_url = self.get_page_url(page_id)
            logger.info(f"{'  ' * depth}Title: {page_title}")
            
            # Get page content
            blocks = self.get_all_blocks(page_id)
            page_content = self.extract_text_from_blocks(blocks, page_title)
            
            if page_content.strip():
                # Create full text with title
                full_text = f"# {page_title}\n\n{page_content}"
                
                # Split into chunks
                chunks = self.text_splitter.split_text(full_text)
                
                # Create Document dictionaries
                for i, chunk in enumerate(chunks):
                    doc = {
                        "page_content": chunk,
                        "metadata": {
                            "source": "notion",
                            "page_id": page_id,
                            "page_title": page_title,
                            "page_url": page_url,
                            "chunk_index": i,
                            "total_chunks": len(chunks),
                            "depth": depth,
                            "workspace": WORKSPACE_NAME,
                            "extracted_at": datetime.now().isoformat()
                        }
                    }
                    documents.append(doc)
                
                logger.info(f"{'  ' * depth}Extracted {len(chunks)} chunks")
                self.stats["chunks_created"] += len(chunks)
                
                # Update sync metadata
                self.sync_metadata["pages_synced"][page_id] = {
                    "title": page_title,
                    "url": page_url,
                    "chunks": len(chunks),
                    "last_sync": datetime.now().isoformat()
                }
            
            self.stats["pages_processed"] += 1
            
            # Recursively extract child pages
            child_pages = self.get_child_pages(page_id)
            if child_pages:
                logger.info(f"{'  ' * depth}Found {len(child_pages)} child pages")
                for child_page_id in child_pages:
                    child_docs = self.extract_page_content(child_page_id, depth + 1, max_depth)
                    documents.extend(child_docs)
        
        except Exception as e:
            logger.error(f"Error extracting page {page_id}: {e}")
            self.stats["errors"] += 1
        
        return documents
    
    def embed_to_chromadb(self, documents: List[Dict]):
        """Embed documents into ChromaDB"""
        if not documents:
            logger.warning("No documents to embed")
            return
        
        logger.info(f"Embedding {len(documents)} documents into ChromaDB...")
        
        try:
            # Prepare texts and metadatas
            texts = [doc["page_content"] for doc in documents]
            metadatas = [doc["metadata"] for doc in documents]
            
            # Create or get collection
            collection_name = f"notion_{WORKSPACE_NAME}".lower().replace(" ", "_")
            
            try:
                # Try to get existing collection
                collection = self.chroma_client.get_collection(
                    name=collection_name,
                    embedding_function=None  # We'll handle embeddings manually
                )
                logger.info(f"Using existing collection: {collection_name}")
            except:
                # Create new collection
                collection = self.chroma_client.create_collection(
                    name=collection_name,
                    metadata={"workspace": WORKSPACE_NAME, "source": "notion"}
                )
                logger.info(f"Created new collection: {collection_name}")
            
            # Use Chroma vectorstore for easier integration
            vectorstore = Chroma(
                client=self.chroma_client,
                collection_name=collection_name,
                embedding_function=self.embeddings,
                persist_directory=CHROMA_PERSIST_DIR
            )
            
            # Add documents in batches
            batch_size = 50
            for i in range(0, len(texts), batch_size):
                batch_texts = texts[i:i+batch_size]
                batch_metadatas = metadatas[i:i+batch_size]
                
                vectorstore.add_texts(
                    texts=batch_texts,
                    metadatas=batch_metadatas
                )
                
                self.stats["chunks_embedded"] += len(batch_texts)
                logger.info(f"Embedded batch {i//batch_size + 1}/{(len(texts)-1)//batch_size + 1} ({len(batch_texts)} chunks)")
            
            logger.info(f"Successfully embedded {self.stats['chunks_embedded']} documents")
            self.sync_metadata["total_chunks"] = self.stats["chunks_embedded"]
            
        except Exception as e:
            logger.error(f"Error embedding to ChromaDB: {e}")
            self.stats["errors"] += 1
            raise
    
    def sync_notion_content(self, page_id: str = None, max_depth: int = 3):
        """Main sync function"""
        self.stats["start_time"] = datetime.now()
        
        logger.info("=" * 60)
        logger.info("Starting Notion Content Sync with Ollama Embeddings")
        logger.info("=" * 60)
        logger.info(f"Embedding Model: {EMBEDDING_MODEL}")
        logger.info(f"Ollama URL: {OLLAMA_BASE_URL}")
        logger.info(f"ChromaDB Path: {CHROMA_PERSIST_DIR}")
        logger.info(f"Workspace: {WORKSPACE_NAME}")
        logger.info("=" * 60)
        
        # Use provided page_id or default
        root_page_id = page_id or PAGE_ID
        
        if not root_page_id:
            logger.error("No PAGE_ID provided. Set PAGE_ID in .env or pass as argument")
            return False
        
        try:
            # Extract content
            logger.info(f"Extracting content from page: {root_page_id}")
            documents = self.extract_page_content(root_page_id, max_depth=max_depth)
            
            if not documents:
                logger.error("No content extracted")
                return False
            
            logger.info(f"Total documents extracted: {len(documents)}")
            
            # Embed to ChromaDB
            self.embed_to_chromadb(documents)
            
            # Save sync metadata
            self._save_sync_metadata()
            
            self.stats["end_time"] = datetime.now()
            duration = (self.stats["end_time"] - self.stats["start_time"]).total_seconds()
            
            logger.info("=" * 60)
            logger.info("Sync Complete!")
            logger.info("=" * 60)
            logger.info(f"Workspace: {WORKSPACE_NAME}")
            logger.info(f"Pages processed: {self.stats['pages_processed']}")
            logger.info(f"Chunks created: {self.stats['chunks_created']}")
            logger.info(f"Chunks embedded: {self.stats['chunks_embedded']}")
            logger.info(f"Errors: {self.stats['errors']}")
            logger.info(f"Duration: {duration:.2f} seconds")
            logger.info(f"Last sync: {self.sync_metadata['last_sync']}")
            logger.info("=" * 60)
            
            return True
            
        except Exception as e:
            logger.error(f"Sync failed: {e}", exc_info=True)
            return False
    
    def get_sync_status(self) -> Dict:
        """Get current sync status"""
        return {
            "last_sync": self.sync_metadata.get("last_sync"),
            "pages_synced": len(self.sync_metadata.get("pages_synced", {})),
            "total_chunks": self.sync_metadata.get("total_chunks", 0),
            "workspace_name": WORKSPACE_NAME,
            "chroma_path": CHROMA_PERSIST_DIR,
            "embedding_model": EMBEDDING_MODEL
        }
    
    def list_synced_pages(self):
        """List all synced pages"""
        pages = self.sync_metadata.get("pages_synced", {})
        
        if not pages:
            logger.info("No pages synced yet")
            return
        
        logger.info(f"\nSynced Pages ({len(pages)}):")
        logger.info("-" * 60)
        
        for page_id, info in pages.items():
            logger.info(f"Title: {info['title']}")
            logger.info(f"  URL: {info['url']}")
            logger.info(f"  Chunks: {info['chunks']}")
            logger.info(f"  Last sync: {info['last_sync']}")
            logger.info("-" * 60)


def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Embed Notion content into ChromaDB using Ollama")
    parser.add_argument("--page-id", help="Notion page ID to sync (overrides .env)")
    parser.add_argument("--max-depth", type=int, default=3, help="Maximum depth for child pages (default: 3)")
    parser.add_argument("--status", action="store_true", help="Show sync status")
    parser.add_argument("--list-pages", action="store_true", help="List all synced pages")
    
    args = parser.parse_args()
    
    try:
        embedder = NotionOllamaEmbedder()
        
        if args.status:
            # Show status
            status = embedder.get_sync_status()
            print("\n" + "=" * 60)
            print("Notion Sync Status")
            print("=" * 60)
            print(f"Workspace: {status['workspace_name']}")
            print(f"Last sync: {status['last_sync'] or 'Never'}")
            print(f"Pages synced: {status['pages_synced']}")
            print(f"Total chunks: {status['total_chunks']}")
            print(f"ChromaDB path: {status['chroma_path']}")
            print(f"Embedding model: {status['embedding_model']}")
            print("=" * 60 + "\n")
            
        elif args.list_pages:
            # List synced pages
            embedder.list_synced_pages()
            
        else:
            # Run sync
            success = embedder.sync_notion_content(
                page_id=args.page_id,
                max_depth=args.max_depth
            )
            
            if success:
                print(f"\nSync completed successfully!")
                print(f"You can now query this content via workspace: {WORKSPACE_NAME}")
            else:
                print(f"\nSync failed. Check logs for details.")
                
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        print(f"\nError: {e}")


if __name__ == "__main__":
    main()
