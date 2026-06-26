import pandas as pd
import numpy as np
import openai
from tqdm.auto import tqdm
import os
import json
import chromadb
from pathlib import Path
from dotenv import load_dotenv
import time
import concurrent.futures
from functools import partial

# Load environment variables from .env file if present
load_dotenv()

# Set your API key
openai.api_key = os.environ.get("OPENAI_API_KEY")

def load_chunked_summaries(json_path):
    """Load chunked summaries from JSON file"""
    with open(json_path, 'r', encoding='utf-8') as file:
        return json.load(file)

# Generate embeddings in batches
def get_embeddings_batch(texts, model="text-embedding-3-small", batch_size=100):
    """
    Generate embeddings for a batch of texts
    Using smaller embedding model for speed
    """
    all_embeddings = []
    
    for i in range(0, len(texts), batch_size):
        batch_texts = texts[i:i+batch_size]
        try:
            response = openai.embeddings.create(
                model=model,
                input=batch_texts
            )
            batch_embeddings = [data.embedding for data in response.data]
            all_embeddings.extend(batch_embeddings)
            # Short sleep to avoid rate limiting
            time.sleep(0.5)
        except Exception as e:
            print(f"Error generating embeddings for batch {i}-{i+batch_size}: {e}")
            # Add None for each failed text
            all_embeddings.extend([None] * len(batch_texts))
            time.sleep(5)  # Longer wait on error
    
    return all_embeddings

def process_chunks_parallel(chunks, max_workers=4, batch_size=20):
    """Process chunks in parallel batches"""
    # Group chunks into larger batches
    batched_chunks = [chunks[i:i+batch_size] for i in range(0, len(chunks), batch_size)]
    
    # Function to process a batch
    def process_batch(batch):
        texts = [chunk["content"] for chunk in batch]
        embeddings = get_embeddings_batch(texts)
        
        # Apply embeddings back to chunks
        for chunk, embedding in zip(batch, embeddings):
            chunk["embedding"] = embedding
        
        return batch
    
    # Process batches in parallel
    processed_chunks = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = []
        for batch in batched_chunks:
            futures.append(executor.submit(process_batch, batch))
        
        # Collect results as they complete
        for future in tqdm(concurrent.futures.as_completed(futures), 
                          total=len(futures), 
                          desc="Processing batches"):
            processed_chunks.extend(future.result())
    
    # Convert to dictionary by ID
    chunks_with_embeddings = {chunk["id"]: chunk for chunk in processed_chunks}
    return chunks_with_embeddings

def create_vector_db(chunks_with_embeddings):
    """Create a Chroma vector database from embeddings"""
    # Initialize Chroma client with persistence
    client = chromadb.PersistentClient(path="./chunked_vector_db")
    
    # Create or get collection
    collection = client.get_or_create_collection(name="book_chunks")
    
    # Add documents with embeddings in batches
    batch_size = 50  # Increased batch size
    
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
    
    print(f"Created vector database with {collection.count()} chunks")
    return client

def main():
    # Check if OPENAI_API_KEY is set
    if not openai.api_key:
        print("Error: OPENAI_API_KEY environment variable not set.")
        print("Please set it using: export OPENAI_API_KEY='your-api-key'")
        return
    
    # Path to the chunks JSON file (from chunking_util.py)
    chunks_path = os.path.join("chunked_summaries", "chunks.json")
    
    if not os.path.exists(chunks_path):
        print(f"Chunks file not found at {chunks_path}")
        print("Run chunking_util.py first to create chunks from book summaries")
        return
    
    print(f"Loading chunks from {chunks_path}")
    chunks = load_chunked_summaries(chunks_path)
    print(f"Loaded {len(chunks)} chunks")
    
    # Generate embeddings with progress bar and add to chunks
    print("Generating embeddings with optimized batching...")
    chunks_with_embeddings = process_chunks_parallel(chunks, max_workers=4, batch_size=50)
    
    # Save embeddings to file
    print("Saving embeddings...")
    with open(os.path.join("chunked_summaries", "chunks_with_embeddings.json"), 'w') as f:
        json.dump(chunks_with_embeddings, f)
    
    # Create vector database
    print("Creating vector database...")
    client = create_vector_db(chunks_with_embeddings)
    
    print("Process completed successfully!")
    print("You can now use query_chunked.py to search your book knowledge base")

if __name__ == "__main__":
    main()