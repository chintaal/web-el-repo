#!/usr/bin/env python3
"""
Fast Vector Embedding Generator for Book Summaries
Optimized for speed with larger chunks, parallel processing, and batch API calls
"""

import os
import argparse
import json
import time
import shutil
from pathlib import Path
from tqdm.auto import tqdm
from chunking_util import process_book_summaries
from genembed_chunked import load_chunked_summaries, process_chunks_parallel, create_vector_db
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def main():
    parser = argparse.ArgumentParser(description="Fast vector embedding generator for book summaries")
    parser.add_argument("--input_dir", type=str, default="San", help="Directory with book summaries")
    parser.add_argument("--chunk_size", type=int, default=1000, help="Size of each chunk in words (larger = faster)")
    parser.add_argument("--overlap", type=int, default=100, help="Overlap between chunks in words")
    parser.add_argument("--max_workers", type=int, default=8, help="Maximum number of parallel workers")
    parser.add_argument("--batch_size", type=int, default=100, help="API batch size")
    parser.add_argument("--model", type=str, default="text-embedding-3-small", 
                        help="Embedding model (text-embedding-3-small is faster than text-embedding-3-large)")
    parser.add_argument("--skip_chunking", action="store_true", help="Skip chunking if already done")
    parser.add_argument("--output_dir", type=str, default="fast_embed_db", help="Output directory for vector database")
    
    args = parser.parse_args()
    
    start_time = time.time()
    
    # Step 1: Check for OpenAI API key
    if not os.environ.get("OPENAI_API_KEY"):
        print("⚠️  Warning: OPENAI_API_KEY environment variable not set.")
        print("Set it using: export OPENAI_API_KEY='your-api-key'")
        return
    
    # Step 2: Create output directories
    chunked_dir = "chunked_summaries"
    os.makedirs(chunked_dir, exist_ok=True)
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Step 3: Process chunking
    if args.skip_chunking and os.path.exists(os.path.join(chunked_dir, "chunks.json")):
        print("📄 Using existing chunks file")
    else:
        print(f"🔪 Chunking book summaries from {args.input_dir}")
        print(f"   Using chunk size: {args.chunk_size} words, overlap: {args.overlap} words")
        process_book_summaries(
            args.input_dir, 
            chunked_dir, 
            args.chunk_size, 
            args.overlap,
            args.max_workers
        )
    
    # Step 4: Load chunks
    chunks_path = os.path.join(chunked_dir, "chunks.json")
    print(f"📂 Loading chunks from {chunks_path}")
    chunks = load_chunked_summaries(chunks_path)
    print(f"   Loaded {len(chunks)} chunks")
    
    # Step 5: Generate embeddings
    print(f"🧠 Generating embeddings with {args.model}")
    print(f"   Using {args.max_workers} parallel workers and batch size {args.batch_size}")
    chunks_with_embeddings = process_chunks_parallel(
        chunks, 
        max_workers=args.max_workers, 
        batch_size=args.batch_size
    )
    
    # Step 6: Save embeddings
    embeddings_path = os.path.join(chunked_dir, "chunks_with_embeddings.json")
    print(f"💾 Saving embeddings to {embeddings_path}")
    with open(embeddings_path, 'w') as f:
        json.dump(chunks_with_embeddings, f)
    
    # Step 7: Create vector database
    print(f"🗄️ Creating vector database in {args.output_dir}")
    
    # If output dir exists and has files, make a backup
    if os.path.exists(args.output_dir) and os.listdir(args.output_dir):
        backup_dir = f"{args.output_dir}_backup_{int(time.time())}"
        print(f"   Making backup of existing database to {backup_dir}")
        shutil.copytree(args.output_dir, backup_dir)
    
    # Create new ChromaDB client with specified output directory
    import chromadb
    client = chromadb.PersistentClient(path=args.output_dir)
    
    # Create or get collection
    collection = client.get_or_create_collection(name="book_chunks")
    
    # Add documents with embeddings in batches
    batch_size = 100
    
    chunks_list = list(chunks_with_embeddings.values())
    for i in tqdm(range(0, len(chunks_list), batch_size), desc="Adding to vector DB"):
        batch = chunks_list[i:i+batch_size]
        
        # Skip entries with None embeddings
        valid_entries = [chunk for chunk in batch if chunk.get('embedding') is not None]
        
        if valid_entries:
            collection.add(
                ids=[chunk["id"] for chunk in valid_entries],
                embeddings=[chunk["embedding"] for chunk in valid_entries],
                documents=[chunk["content"] for chunk in valid_entries],
                metadatas=[{
                    "book_title": chunk["book_title"],
                    "chunk_index": chunk["chunk_index"],
                    "total_chunks": chunk["total_chunks"]
                } for chunk in valid_entries]
            )
    
    end_time = time.time()
    elapsed_minutes = (end_time - start_time) / 60
    
    print(f"✨ Process completed successfully in {elapsed_minutes:.1f} minutes!")
    print(f"📊 Created vector database with {collection.count()} chunks")
    print(f"🚀 You can now use query_chunked.py to search your book knowledge base")
    print(f"   Example: python query_chunked.py \"What are the best strategies for time management?\"")

if __name__ == "__main__":
    main()