"""
Multi-Model Agent RAG (Ollama Backend) — Single-File Runner
Author: ChatGPT
Date: 2025-11-15

Usage
-----
1) Cài đặt:
   pip install ollama pyyaml langchain-ollama langchain-chroma langchain-core

2) Chạy Ollama (nếu chưa):
   ollama serve

3) Kéo các model cần (theo agents.config.yaml):
   ollama pull qwen3:4b
   ollama pull gpt-oss:20b
   ollama pull nomic-embed-text

4) Kiểm tra/tuỳ biến cấu hình trong: agents.config.yaml
5) Chuẩn bị dữ liệu *.txt vào thư mục ./data
6) Chạy:
   python rag_ollama_agents.py
"""

import os
import sys
import json
import time
import yaml
from typing import List, Dict, Any, Optional, Tuple

# Fix Windows console encoding for emoji
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except:
        pass

import ollama
try:
    from langchain_ollama import OllamaEmbeddings
except ImportError:
    from langchain_community.embeddings import OllamaEmbeddings

try:
    from langchain_chroma import Chroma
except ImportError:
    from langchain_community.vectorstores import Chroma

from langchain.text_splitter import RecursiveCharacterTextSplitter
try:
    from langchain_core.documents import Document
except ImportError:
    from langchain.docstore.document import Document


# -------------------------
# Utilities
# -------------------------
def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)


def load_yaml(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_text(path: str, content: str):
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def call_ollama_chat(model: str, system_prompt: str, user_prompt: str, params: Dict[str, Any]) -> str:
    """
    Thin wrapper cho Ollama chat() — trả về content string.
    params -> map thẳng vào `options` (temperature, top_p, num_ctx, top_k, repeat_penalty, ...).
    """
    print(f"  🤖 Calling Ollama model: {model} (prompt length: {len(user_prompt)} chars)")
    t_start = time.time()
    
    try:
        resp = ollama.chat(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt or ""},
                {"role": "user", "content": user_prompt},
            ],
            options=params or {},
        )
        elapsed = time.time() - t_start
        print(f"  ✅ Ollama response received in {elapsed:.2f}s")
        return resp["message"]["content"]
    except Exception as e:
        elapsed = time.time() - t_start
        print(f"  ❌ Ollama call failed after {elapsed:.2f}s: {e}")
        raise


def render_template(template: str, **kwargs) -> str:
    return template.format(**kwargs)


def truncate_tokens(text: str, max_chars: int = 8000) -> str:
    # Với Ollama, không có tokenizer chuẩn hoá chung; dùng char-limit để an toàn.
    return text if len(text) <= max_chars else (text[:max_chars] + " ...[truncated]")


# -------------------------
# Data Loading
# -------------------------
def load_text_files(folder: str) -> List[Document]:
    docs: List[Document] = []
    for filename in os.listdir(folder):
        if filename.endswith(".txt"):
            path = os.path.join(folder, filename)
            content = None
            # Try UTF-8 first, then utf-8-sig, then latin-1 fallback
            for enc in ("utf-8", "utf-8-sig", "latin-1"):
                try:
                    with open(path, "r", encoding=enc, errors="strict") as f:
                        content = f.read()
                    break
                except Exception:
                    content = None
            if content is None:
                # Last resort: binary decode ignoring errors
                with open(path, "rb") as f:
                    content = f.read().decode("utf-8", errors="ignore")
            docs.append(Document(page_content=content, metadata={"source": filename}))
    return docs


# -------------------------
# Multi-Model Agent RAG
# -------------------------
class MultiModelRAG:
    def __init__(self, cfg_path: str = "agents.config.yaml"):
        assert os.path.exists(cfg_path), f"Config file not found: {cfg_path}"
        self.cfg = load_yaml(cfg_path)

        # Paths
        self.data_path = self.cfg["global"]["data_path"]
        self.chroma_path = self.cfg["global"]["chroma_path"]
        ensure_dir(self.data_path)
        ensure_dir(self.chroma_path)

        # Embeddings
        self.emb_model = self.cfg["embeddings"]["model"]
        self.embeddings = OllamaEmbeddings(model=self.emb_model)

        # Text splitter
        ts = self.cfg["chunking"]
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=ts["chunk_size"],
            chunk_overlap=ts["chunk_overlap"],
            separators=ts.get("separators") or ["\n\n", "\n", ". ", " ", ""],
            length_function=len,
            keep_separator=True,
        )

        self.vectorstore = None
        self._maybe_bootstrap_example()

        # Build or load index
        self._build_or_load_vectorstore()

    # -------------------------
    # Bootstrap a demo doc if empty
    # -------------------------
    def _maybe_bootstrap_example(self):
        if not os.listdir(self.data_path):
            with open(os.path.join(self.data_path, "example.txt"), "w", encoding="utf-8") as f:
                f.write(
                    "Ollama là nền tảng chạy LLM cục bộ. Mẫu này minh hoạ pipeline RAG nhiều tầng: "
                    "query rewrite, context refine, answer, post-edit."
                )

    # -------------------------
    # Vectorstore
    # -------------------------
    def _build_or_load_vectorstore(self):
        need_build = not (os.path.exists(self.chroma_path) and os.listdir(self.chroma_path))
        if need_build:
            print(f"🔧 Building new vectorstore...")
            print(f"  📂 Loading text files from: {self.data_path}")
            docs = load_text_files(self.data_path)
            print(f"  📄 Loaded {len(docs)} documents")
            
            print(f"  ✂️ Splitting documents into chunks...")
            chunks = self.splitter.split_documents(docs)
            print(f"  📦 Created {len(chunks)} chunks")
            
            for i, d in enumerate(chunks):
                d.metadata["chunk_id"] = i  # phục vụ log/citation
            
            print(f"  🔧 Indexing {len(chunks)} chunks with embeddings `{self.emb_model}` ...")
            print(f"     (This may take a while for first-time embedding...)")
            t_embed = time.time()
            
            self.vectorstore = Chroma.from_documents(
                chunks, embedding=self.embeddings, persist_directory=self.chroma_path
            )
            
            print(f"  💾 Persisting vectorstore...")
            self.vectorstore.persist()
            print(f"✅ Vectorstore built & persisted in {time.time()-t_embed:.2f}s")
        else:
            print("📦 Loading existing vectorstore ...")
            t_load = time.time()
            
            # Load Notion collection directly
            # The embedder creates collection with name: notion_{workspace_name}
            collection_name = "notion_notion_content"
            
            try:
                print(f"   🔍 Attempting to load collection: {collection_name}")
                self.vectorstore = Chroma(
                    persist_directory=self.chroma_path,
                    embedding_function=self.embeddings,
                    collection_name=collection_name
                )
            except Exception as e:
                print(f"   ⚠️  Could not load Notion collection: {e}")
                print(f"   📦 Falling back to default collection")
                self.vectorstore = Chroma(
                    persist_directory=self.chroma_path,
                    embedding_function=self.embeddings
                )
            
            # Get and display database stats
            try:
                collection = self.vectorstore._collection
                total_count = collection.count()
                
                print(f"✅ Vectorstore loaded in {time.time()-t_load:.2f}s")
                print(f"   📊 Database Statistics:")
                print(f"      Collection: {collection.name}")
                print(f"      Total vectors: {total_count}")
                print(f"      Embedding model: {self.emb_model}")
                print(f"      Storage path: {self.chroma_path}")
                
                # Try to get unique sources count
                try:
                    # Get all metadata
                    results = collection.get(include=["metadatas"])
                    sources = set()
                    for metadata in results.get('metadatas', []):
                        if metadata and 'source' in metadata:
                            sources.add(metadata['source'])
                    
                    if sources:
                        print(f"      Unique sources: {len(sources)}")
                        print(f"      Sources:")
                        for src in sorted(sources):
                            print(f"         • {src}")
                except Exception:
                    pass
                    
            except Exception as e:
                print(f"✅ Vectorstore loaded in {time.time()-t_load:.2f}s")
                print(f"   ⚠️ Could not retrieve stats: {e}")

    # -------------------------
    # Pipeline Stages
    # -------------------------
    def _stage_query_rewrite(self, question: str) -> Dict[str, Any]:
        s = self.cfg["stages"]["query_rewrite"]
        if not s.get("enabled", True):
            return {"rewritten_query": question, "expansions": []}

        sys = s.get("system_prompt", "")
        ins = s.get("instruction", "")
        params = s.get("params", {}) or {}
        prompt = render_template(ins, question=question)

        out = call_ollama_chat(s["model"], sys, prompt, params).strip()
        # Expect JSON; fallback an toàn
        try:
            data = json.loads(out)
            rewritten = data.get("rewritten_query") or question
            expansions = data.get("expansions") or []
        except Exception:
            rewritten = out if len(out) > 0 else question
            expansions = []
        return {"rewritten_query": rewritten, "expansions": expansions, "raw": out}

    def _retrieve_parent_child(self, query: str, k: int) -> List[Document]:
        """
        Parent-Child / Hierarchical Retrieval
        
        Flow:
        1. Search by chunks (rank individual chunks)
        2. Group chunks by parent document (page_id, doc_id, etc.)
        3. Rank parent documents by aggregated chunk scores
        4. Fetch ALL chunks from top N parent documents
        5. Optionally include neighbor chunks for context
        """
        pc_cfg = self.cfg["retriever"]["parent_child"]
        group_by = pc_cfg.get("group_by", "page_id")
        top_parents = pc_cfg.get("top_parents", 3)
        ranking_method = pc_cfg.get("ranking_method", "max_score")
        include_neighbors = pc_cfg.get("include_neighbors", True)
        neighbor_distance = pc_cfg.get("neighbor_distance", 1)
        
        print(f"\n  🔎 [Parent-Child Retrieval] Query: '{query[:80]}...'")
        print(f"     Mode: Hierarchical (group by '{group_by}')")
        print(f"     Top parents: {top_parents}")
        print(f"     Ranking: {ranking_method}")
        
        # Step 1: Search by chunks (retrieve more chunks for better parent ranking)
        search_k = k * 3  # Get more chunks to find best parents
        print(f"\n  📍 Step 1: Initial chunk search (k={search_k})")
        
        try:
            docs_and_scores = self.vectorstore.similarity_search_with_score(query, k=search_k)
            print(f"     ✅ Retrieved {len(docs_and_scores)} chunks")
        except AttributeError:
            # Fallback
            retriever = self.vectorstore.as_retriever(search_kwargs={"k": search_k})
            docs = retriever.invoke(query) if hasattr(retriever, 'invoke') else retriever.get_relevant_documents(query)
            docs_and_scores = [(doc, 0.0) for doc in docs]
            print(f"     ⚠️ Fallback mode (no scores)")
        
        # Step 2: Group by parent document
        print(f"\n  📂 Step 2: Grouping chunks by parent '{group_by}'")
        parent_groups = {}  # {parent_id: [(doc, score), ...]}
        
        for doc, score in docs_and_scores:
            parent_id = doc.metadata.get(group_by)
            if not parent_id:
                # Fallback to source if group_by field missing
                parent_id = doc.metadata.get('source', 'unknown')
            
            if parent_id not in parent_groups:
                parent_groups[parent_id] = []
            parent_groups[parent_id].append((doc, score))
        
        print(f"     ✅ Found {len(parent_groups)} unique parent documents")
        
        # Step 3: Rank parent documents
        print(f"\n  📊 Step 3: Ranking parents by '{ranking_method}'")
        parent_rankings = []
        
        for parent_id, chunks_with_scores in parent_groups.items():
            scores = [score for _, score in chunks_with_scores]
            
            if ranking_method == "max_score":
                parent_score = min(scores)  # ChromaDB: lower = better
            elif ranking_method == "avg_score":
                parent_score = sum(scores) / len(scores)
            elif ranking_method == "sum_score":
                parent_score = sum(scores)
            else:
                parent_score = min(scores)
            
            parent_rankings.append({
                'parent_id': parent_id,
                'score': parent_score,
                'num_chunks': len(chunks_with_scores),
                'chunks': chunks_with_scores
            })
        
        # Sort by score (lower is better for L2 distance)
        parent_rankings.sort(key=lambda x: x['score'])
        
        # Show rankings
        print(f"     🏆 Parent Document Rankings:")
        for i, p in enumerate(parent_rankings[:top_parents], 1):
            print(f"        {i}. {p['parent_id']}")
            print(f"           Score: {p['score']:.4f} | Chunks: {p['num_chunks']}")
        
        # Step 4: Fetch ALL chunks from top N parents
        print(f"\n  📦 Step 4: Fetching all chunks from top {top_parents} parents")
        top_parent_ids = set(p['parent_id'] for p in parent_rankings[:top_parents])
        
        # Query database for all chunks from these parents
        all_parent_chunks = []
        
        try:
            collection = self.vectorstore._collection
            
            for parent_id in top_parent_ids:
                # Query with metadata filter
                where_clause = {group_by: parent_id}
                results = collection.get(
                    where=where_clause,
                    include=["documents", "metadatas"]
                )
                
                if results and results.get('documents'):
                    for i, (doc_text, metadata) in enumerate(zip(
                        results['documents'], 
                        results['metadatas']
                    )):
                        doc = Document(page_content=doc_text, metadata=metadata)
                        all_parent_chunks.append(doc)
                
                print(f"     • {parent_id}: {len(results.get('documents', []))} chunks")
        
        except Exception as e:
            print(f"     ⚠️ Could not fetch all parent chunks: {e}")
            print(f"     📦 Falling back to initially retrieved chunks")
            # Use chunks we already have
            for p in parent_rankings[:top_parents]:
                for doc, _ in p['chunks']:
                    all_parent_chunks.append(doc)
        
        print(f"     ✅ Total chunks from parents: {len(all_parent_chunks)}")
        
        # Step 5: Include neighbor chunks if enabled
        if include_neighbors and neighbor_distance > 0:
            print(f"\n  🔗 Step 5: Including neighbor chunks (distance={neighbor_distance})")
            all_parent_chunks = self._include_neighbor_chunks(
                all_parent_chunks, 
                neighbor_distance
            )
            print(f"     ✅ Total after neighbors: {len(all_parent_chunks)}")
        
        # Deduplicate by chunk_id
        seen = set()
        unique_chunks = []
        for doc in all_parent_chunks:
            chunk_id = (
                doc.metadata.get('chunk_id'), 
                doc.metadata.get(group_by),
                doc.page_content[:100]  # Use content hash as fallback
            )
            if chunk_id not in seen:
                seen.add(chunk_id)
                unique_chunks.append(doc)
        
        print(f"\n  ✅ Final result: {len(unique_chunks)} unique chunks")
        print(f"     📊 Distribution:")
        
        # Show distribution
        dist = {}
        for doc in unique_chunks:
            pid = doc.metadata.get(group_by, 'unknown')
            dist[pid] = dist.get(pid, 0) + 1
        
        for pid in sorted(dist.keys()):
            print(f"        • {pid}: {dist[pid]} chunks")
        
        return unique_chunks
    
    def _include_neighbor_chunks(
        self, 
        chunks: List[Document], 
        distance: int
    ) -> List[Document]:
        """
        Include neighbor chunks (chunks before/after in the same document)
        """
        result = list(chunks)  # Start with existing chunks
        
        try:
            collection = self.vectorstore._collection
            
            # Group by parent to find neighbors
            by_parent = {}
            for doc in chunks:
                parent_id = doc.metadata.get('page_id') or doc.metadata.get('source')
                chunk_idx = doc.metadata.get('chunk_index')
                
                if parent_id and chunk_idx is not None:
                    if parent_id not in by_parent:
                        by_parent[parent_id] = []
                    by_parent[parent_id].append(chunk_idx)
            
            # For each parent, fetch neighbor chunks
            for parent_id, chunk_indices in by_parent.items():
                # Find min/max range
                min_idx = min(chunk_indices)
                max_idx = max(chunk_indices)
                
                # Expand range
                target_indices = set()
                for idx in chunk_indices:
                    for offset in range(-distance, distance + 1):
                        target_indices.add(idx + offset)
                
                # Fetch missing indices
                for idx in target_indices:
                    if idx >= 0 and idx not in chunk_indices:
                        # Try to fetch this chunk
                        where_clause = {
                            'page_id': parent_id,
                            'chunk_index': idx
                        }
                        try:
                            results = collection.get(
                                where=where_clause,
                                include=["documents", "metadatas"],
                                limit=1
                            )
                            if results and results.get('documents'):
                                doc = Document(
                                    page_content=results['documents'][0],
                                    metadata=results['metadatas'][0]
                                )
                                result.append(doc)
                        except:
                            continue
        
        except Exception as e:
            print(f"     ⚠️ Could not fetch neighbors: {e}")
        
        return result

    def _retrieve(self, query: str, k: int) -> List[Document]:
        """
        Retrieve documents with detailed logging of database stats and similarity scores
        Supports both standard and parent-child retrieval modes
        """
        # Check if parent-child mode is enabled
        pc_enabled = self.cfg["retriever"].get("parent_child", {}).get("enabled", False)
        
        if pc_enabled:
            return self._retrieve_parent_child(query, k)
        
        # Standard retrieval (original implementation)
        print(f"\n  🔎 [Retrieval] Query: '{query[:80]}...'")
        print(f"     Requested top-k: {k}")
        
        # Get collection stats
        try:
            collection = self.vectorstore._collection
            total_docs = collection.count()
            print(f"     📊 Total vectors in database: {total_docs}")
        except Exception as e:
            print(f"     ⚠️ Could not get collection stats: {e}")
        
        # Perform similarity search with scores
        print(f"     🧮 Computing similarity scores...")
        t_search = time.time()
        
        try:
            # Use similarity_search_with_score for detailed results
            docs_and_scores = self.vectorstore.similarity_search_with_score(query, k=k)
            elapsed = time.time() - t_search
            
            print(f"     ✅ Search completed in {elapsed:.3f}s")
            print(f"     📝 Retrieved {len(docs_and_scores)} document(s):\n")
            
            # Log each result with details
            for i, (doc, score) in enumerate(docs_and_scores, 1):
                source = doc.metadata.get('source', 'unknown')
                chunk_id = doc.metadata.get('chunk_id', 'N/A')
                content_preview = doc.page_content[:100].replace('\n', ' ')
                
                # ChromaDB uses L2 distance (lower is better)
                # Convert to similarity percentage (rough approximation)
                similarity_pct = max(0, 100 - (score * 10))
                
                print(f"     [{i}] Score: {score:.4f} (~{similarity_pct:.1f}% similar)")
                print(f"         Source: {source} | Chunk: {chunk_id}")
                print(f"         Preview: {content_preview}...")
                print()
            
            # Return just the documents (without scores) for compatibility
            return [doc for doc, score in docs_and_scores]
            
        except AttributeError:
            # Fallback for older versions without similarity_search_with_score
            print(f"     ⚠️ Using fallback retrieval (no scores available)")
            retriever = self.vectorstore.as_retriever(search_kwargs={"k": k})
            try:
                docs = retriever.invoke(query)
            except AttributeError:
                docs = retriever.get_relevant_documents(query)
            
            print(f"     ✅ Retrieved {len(docs)} document(s)")
            return docs

    def _stage_context_refine(
        self, question: str, docs: List[Document]
    ) -> Dict[str, Any]:
        print(f"\n  🔍 [Context Refine] Input: {len(docs)} chunks")
        
        s = self.cfg["stages"]["context_refine"]
        if not s.get("enabled", True):
            print(f"     ⏭️ Stage disabled - keeping all chunks")
            # gộp text thô làm context
            merged = self._merge_docs_plain(docs)
            return {"refined_context": merged, "kept_ids": [d.metadata.get("chunk_id") for d in docs]}

        sys = s.get("system_prompt", "")
        ins = s.get("instruction", "")
        params = s.get("params", {}) or {}

        # Build CHUNKS string (ngắn gọn, có nguồn & id)
        print(f"     📝 Preparing chunks for LLM filtering...")
        chunks_texts = []
        chunk_map = {}  # Map chunk_id to document
        
        for d in docs:
            src = d.metadata.get("source", "unknown")
            cid = d.metadata.get("chunk_id")
            content = d.page_content.replace("\n", " ").strip()
            content = truncate_tokens(content, self.cfg["limits"]["chunk_char_max"])
            chunks_texts.append(f"[{cid}] ({src}) {content}")
            chunk_map[cid] = {"source": src, "preview": content[:80]}
        
        joined = "\n".join(chunks_texts)
        prompt = render_template(ins, question=question, chunks=joined)

        out = call_ollama_chat(s["model"], sys, prompt, params).strip()
        
        # Expect JSON; fallback plain text
        refined_context, kept_ids = "", []
        try:
            data = json.loads(out)
            refined_context = data.get("refined_context", "")
            kept_ids = data.get("keep_ids", [])
            print(f"\n     ✅ LLM filtering successful")
        except Exception as e:
            print(f"\n     ⚠️ JSON parse failed: {e}")
            print(f"        Using fallback - keeping all chunks")
            refined_context = out
            # nếu không parse được thì giữ tất cả
            kept_ids = [d.metadata.get("chunk_id") for d in docs]

        # Nếu refined_context trống, fallback gộp thô
        if not refined_context.strip():
            print(f"     ⚠️ Refined context empty - using raw merge")
            refined_context = self._merge_docs_plain(docs)
        
        # Show filtering results
        kept_set = set(kept_ids)
        filtered_out = len(docs) - len(kept_set)
        
        print(f"\n     📊 Context Refinement Results:")
        print(f"        Input chunks: {len(docs)}")
        print(f"        Kept chunks: {len(kept_set)}")
        print(f"        Filtered out: {filtered_out}")
        
        if kept_set and kept_set != set(d.metadata.get("chunk_id") for d in docs):
            print(f"\n     ✅ Kept chunks:")
            for cid in sorted(kept_set):
                if cid in chunk_map:
                    info = chunk_map[cid]
                    print(f"        • [{cid}] {info['source']}: {info['preview']}...")
            
            print(f"\n     ❌ Filtered out chunks:")
            for d in docs:
                cid = d.metadata.get("chunk_id")
                if cid not in kept_set and cid in chunk_map:
                    info = chunk_map[cid]
                    print(f"        • [{cid}] {info['source']}: {info['preview']}...")
        else:
            print(f"        (All chunks kept)")
        
        return {"refined_context": refined_context, "kept_ids": kept_ids, "raw": out}

    def _stage_answer(self, question: str, refined_context: str) -> str:
        s = self.cfg["stages"]["answer"]
        sys = s.get("system_prompt", "")
        ins = s.get("instruction", "")
        params = s.get("params", {}) or {}

        ctx = truncate_tokens(refined_context, self.cfg["limits"]["context_char_max"])
        prompt = render_template(ins, question=question, context=ctx)
        out = call_ollama_chat(s["model"], sys, prompt, params).strip()
        return out

    def _stage_post_edit(self, raw_answer: str, sources: List[Dict[str, Any]]) -> str:
        s = self.cfg["stages"]["post_edit"]
        if not s.get("enabled", True):
            return raw_answer

        sys = s.get("system_prompt", "")
        ins = s.get("instruction", "")
        params = s.get("params", {}) or {}

        # Nguồn gốc/citation compact
        src_lines = []
        for sdoc in sources:
            src_lines.append(f"- [{sdoc.get('chunk_id')}] {sdoc.get('source')}")

        src_block = "\n".join(src_lines) if src_lines else "N/A"
        prompt = render_template(ins, answer=raw_answer, sources=src_block)
        out = call_ollama_chat(s["model"], sys, prompt, params).strip()
        return out

    # -------------------------
    # Helpers
    # -------------------------
    def _merge_docs_plain(self, docs: List[Document]) -> str:
        parts = []
        for d in docs:
            src = d.metadata.get("source", "unknown")
            cid = d.metadata.get("chunk_id")
            parts.append(f"[{cid}] ({src})\n{d.page_content}")
        return "\n\n".join(parts)

    # -------------------------
    # Public API
    # -------------------------
    def ask(self, question: str) -> Dict[str, Any]:
        t0 = time.time()
        print(f"\n🔍 [Stage 0] Processing question: {question[:100]}...")

        # 1) Query rewrite
        print("⚙️ [Stage 1] Query rewrite starting...")
        qr = self._stage_query_rewrite(question)
        rewritten = qr["rewritten_query"]
        expansions = qr.get("expansions", [])
        print(f"✅ [Stage 1] Query rewrite done ({time.time()-t0:.2f}s) -> '{rewritten[:50]}...'")

        # 2) Retrieval (dùng rewritten + expansions nếu có)
        print("\n⚙️ [Stage 2] Retrieval starting...")
        k = self.cfg["retriever"]["k"]
        queries = [rewritten] + [q for q in expansions if isinstance(q, str)]
        
        print(f"  📋 Total queries to execute: {len(queries)}")
        for i, q in enumerate(queries, 1):
            print(f"     Query {i}: '{q[:70]}...'")
        
        seen = set()
        docs: List[Document] = []
        query_results = {}
        
        for idx, q in enumerate(queries, 1):
            if q in seen:
                print(f"\n  ⏭️ Skipping duplicate query {idx}")
                continue
            seen.add(q)
            
            print(f"\n  🔍 Executing query {idx}/{len(queries)}...")
            retrieved = self._retrieve(q, k=k)
            docs.extend(retrieved)
            query_results[idx] = len(retrieved)
        
        print(f"\n  📊 Query Results Summary:")
        total_retrieved = sum(query_results.values())
        for qidx, count in query_results.items():
            print(f"     Query {qidx}: {count} chunks")
        print(f"     Total retrieved: {total_retrieved} chunks (before deduplication)")
        
        # deduplicate theo (source, chunk_id)
        print(f"\n  🔄 Deduplicating chunks...")
        uniq = {}
        duplicate_count = 0
        
        for d in docs:
            key = (d.metadata.get("source"), d.metadata.get("chunk_id"))
            if key not in uniq:
                uniq[key] = d
            else:
                duplicate_count += 1
        
        docs = list(uniq.values())
        
        print(f"     Duplicates removed: {duplicate_count}")
        print(f"     Unique chunks kept: {len(docs)}")
        
        # Show distribution by source
        source_dist = {}
        for d in docs:
            src = d.metadata.get("source", "unknown")
            source_dist[src] = source_dist.get(src, 0) + 1
        
        print(f"\n  📁 Distribution by source:")
        for src, count in sorted(source_dist.items(), key=lambda x: x[1], reverse=True):
            print(f"     • {src}: {count} chunk(s)")
        
        print(f"\n✅ [Stage 2] Retrieved {len(docs)} unique chunks ({time.time()-t0:.2f}s)")

        # 3) Context refine
        print("⚙️ [Stage 3] Context refine starting...")
        cr = self._stage_context_refine(question, docs)
        refined_context = cr["refined_context"]
        print(f"✅ [Stage 3] Context refined ({time.time()-t0:.2f}s)")

        # Chuẩn bị nguồn
        kept_ids = set(cr.get("kept_ids", []))
        used_sources = []
        for d in docs:
            cid = d.metadata.get("chunk_id")
            if (not kept_ids) or (cid in kept_ids):
                used_sources.append({"source": d.metadata.get("source"), "chunk_id": cid})

        # 4) Answer
        print("⚙️ [Stage 4] Answer generation starting...")
        raw_answer = self._stage_answer(question, refined_context)
        print(f"✅ [Stage 4] Answer generated ({time.time()-t0:.2f}s)")

        # 5) Post-edit
        print("⚙️ [Stage 5] Post-edit starting...")
        final_answer = self._stage_post_edit(raw_answer, used_sources)
        print(f"✅ [Stage 5] Post-edit done ({time.time()-t0:.2f}s)")

        elapsed = time.time() - t0
        return {
            "question": question,
            "rewritten_query": rewritten,
            "expansions": expansions,
            "answer_raw": raw_answer,
            "answer": final_answer,
            "sources": used_sources,
            "elapsed_sec": round(elapsed, 2),
        }


# -------------------------
# CLI Entrypoint
# -------------------------
if __name__ == "__main__":
    cfg_path = os.environ.get("AGENTS_CFG", "agents.config.yaml")
    agent = MultiModelRAG(cfg_path)

    print("\n🤖 Multi‑Model Agent RAG (Ollama) sẵn sàng!")
    print("Gõ 'exit' để thoát.\n")
    while True:
        q = input("Bạn: ").strip()
        if q.lower() in ("exit", "quit"):
            print("👋 Tạm biệt!")
            break

        result = agent.ask(q)
        print("\n💬 Trả lời:")
        print(result["answer"])
        if result["sources"]:
            print("\n📚 Nguồn (chunk_id → file):")
            for s in result["sources"]:
                print(f"  [{s['chunk_id']}] {s['source']}")
        print(f"\n⏱️ Thời gian: {result['elapsed_sec']}s")
        print("────────────────────────────────────────")