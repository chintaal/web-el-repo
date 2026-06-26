import pandas as pd
import numpy as np
import openai
from tqdm.auto import tqdm
import os
import glob
import chromadb
from pathlib import Path

# Set your API key
openai.api_key = os.environ["OPENAI_API_KEY"]

def read_markdown_files(directory):
    """Read all markdown files from directory and return as DataFrame"""
    all_summaries = []
    
    # Get all markdown files
    files = glob.glob(f"{directory}/*.md")
    
    for file_path in tqdm(files, desc="Reading files"):
        with open(file_path, 'r', encoding='utf-8') as file:
            content = file.read()
            book_title = Path(file_path).stem.replace('.md', '')
            all_summaries.append({
                "title": book_title,
                "summary": content
            })
    
    return pd.DataFrame(all_summaries)

# Generate embeddings
def get_embedding(text):
    try:
        response = openai.embeddings.create(
            model="text-embedding-3-large",  # or text-embedding-3-small for cost-efficiency
            input=text
        )
        return response.data[0].embedding
    except Exception as e:
        print(f"Error generating embedding: {e}")
        return None

def create_vector_db(df):
    """Create a Chroma vector database from embeddings"""
    # Initialize Chroma client with persistence
    client = chromadb.PersistentClient(path="./vector_db")
    
    # Create or get collection
    collection = client.get_or_create_collection(name="book_summaries")
    
    # Add documents with embeddings in batches
    batch_size = 10
    
    for i in tqdm(range(0, len(df), batch_size), desc="Adding to vector DB"):
        batch_df = df.iloc[i:i+batch_size]
        
        # Skip entries with None embeddings
        valid_entries = batch_df.dropna(subset=['embedding'])
        
        if not valid_entries.empty:
            collection.add(
                ids=[str(j) for j in range(i, i + len(valid_entries))],
                embeddings=valid_entries.embedding.tolist(),
                documents=valid_entries.summary.tolist(),
                metadatas=[{"title": title} for title in valid_entries.title]
            )
    
    print(f"Created vector database with {collection.count()} documents")
    return client

def main():
    # Path to the San directory containing book summary markdown files
    san_dir = os.path.join(os.path.dirname(__file__), "San")
    
    print(f"Reading markdown files from {san_dir}")
    df = read_markdown_files(san_dir)
    print(f"Found {len(df)} book summaries")
    
    # Generate embeddings with progress bar
    print("Generating embeddings...")
    tqdm.pandas(desc="Processing")
    df["embedding"] = df.summary.progress_apply(lambda x: get_embedding(x))
    
    # Save the dataframe with embeddings for backup
    df_without_embeddings = df.drop(columns=['embedding'])
    df_without_embeddings.to_csv("book_summaries.csv", index=False)
    
    # Save embeddings separately for efficient loading
    embeddings_dict = {row.title: row.embedding for _, row in df.iterrows() if row.embedding is not None}
    np.save("book_embeddings.npy", embeddings_dict, allow_pickle=True)
    
    # Create vector database
    print("Creating vector database...")
    client = create_vector_db(df)
    
    print("Process completed successfully!")

if __name__ == "__main__":
    main()