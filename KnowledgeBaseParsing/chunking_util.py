import re
import json
import os
from pathlib import Path
from tqdm.auto import tqdm
import concurrent.futures

def chunk_text(text, chunk_size=500, overlap=100, min_chunk_size=50):
    """
    Split text into chunks with specified size and overlap
    
    Args:
        text: Text to chunk
        chunk_size: Target size of each chunk (in words)
        overlap: Number of words to overlap between chunks
        min_chunk_size: Minimum chunk size (in words)
        
    Returns:
        List of text chunks
    """
    # Split text into words
    words = text.split()
    
    # If text is shorter than chunk_size, return as is
    if len(words) <= chunk_size:
        return [text]
    
    chunks = []
    start = 0
    
    while start < len(words):
        # Find end of chunk
        end = min(start + chunk_size, len(words))
        
        # Extract chunk
        chunk = " ".join(words[start:end])
        
        # Only add chunks that meet the minimum size
        if end - start >= min_chunk_size:
            chunks.append(chunk)
        
        # Move start position, taking overlap into account
        start += chunk_size - overlap
    
    return chunks

def process_file(file_path, chunk_size=500, overlap=100):
    """Process a single file into chunks"""
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            content = file.read()
            book_title = file_path.stem
            
            # Chunk the content
            chunks = chunk_text(content, chunk_size, overlap)
            
            # Create metadata for each chunk
            result = []
            for i, chunk in enumerate(chunks):
                chunk_data = {
                    "id": f"{book_title}_{i}",
                    "book_title": book_title,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "content": chunk
                }
                result.append(chunk_data)
                
            return result
    except Exception as e:
        print(f"Error processing {file_path}: {e}")
        return []

def process_book_summaries(directory, output_dir="chunked_summaries", chunk_size=500, overlap=100, max_workers=8):
    """
    Process all book summaries in the directory, chunking them and saving with metadata
    Uses parallel processing for speed
    
    Args:
        directory: Directory containing markdown book summaries
        output_dir: Directory to save chunked summaries
        chunk_size: Target size of each chunk (in words)
        overlap: Number of words to overlap between chunks
        max_workers: Maximum number of parallel workers
    """
    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)
    
    # Get all markdown files
    files = list(Path(directory).glob("*.md"))
    
    # Process files in parallel
    all_chunks = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as executor:
        # Start the processing tasks
        future_to_file = {
            executor.submit(process_file, file_path, chunk_size, overlap): file_path 
            for file_path in files
        }
        
        # Process as they complete
        for future in tqdm(concurrent.futures.as_completed(future_to_file), 
                          total=len(future_to_file),
                          desc="Chunking summaries"):
            file_path = future_to_file[future]
            try:
                chunks = future.result()
                all_chunks.extend(chunks)
            except Exception as exc:
                print(f'{file_path} generated an exception: {exc}')
    
    # Save all chunks to a single JSON file
    with open(os.path.join(output_dir, "chunks.json"), 'w', encoding='utf-8') as f:
        json.dump(all_chunks, f)
    
    print(f"Created {len(all_chunks)} chunks from {len(files)} book summaries")
    print(f"Chunks saved to {os.path.join(output_dir, 'chunks.json')}")
    
    return all_chunks

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Chunk book summaries for better embedding")
    parser.add_argument("--input_dir", type=str, default="San", help="Directory with book summaries")
    parser.add_argument("--output_dir", type=str, default="chunked_summaries", help="Output directory")
    parser.add_argument("--chunk_size", type=int, default=500, help="Size of each chunk in words")
    parser.add_argument("--overlap", type=int, default=100, help="Overlap between chunks in words")
    parser.add_argument("--max_workers", type=int, default=8, help="Maximum number of parallel workers")
    parser.add_argument("--larger_chunks", action="store_true", help="Use larger chunks (1000 words) for fewer API calls")
    
    args = parser.parse_args()
    
    # If larger chunks requested, override chunk size
    if args.larger_chunks:
        args.chunk_size = 1000
        args.overlap = 200
        print("Using larger chunks: 1000 words with 200 word overlap")
    
    process_book_summaries(
        args.input_dir, 
        args.output_dir, 
        args.chunk_size, 
        args.overlap,
        args.max_workers
    )