import os
import openai
import chromadb
import argparse
import json
from collections import defaultdict
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from dotenv import load_dotenv

# Load environment variables from .env file if present
load_dotenv()

# Set your API key
openai.api_key = os.environ.get("OPENAI_API_KEY")

console = Console()

def get_embedding(text, model="text-embedding-3-small"):
    """Generate embedding for query text using the specified model"""
    try:
        response = openai.embeddings.create(
            model=model,
            input=text
        )
        return response.data[0].embedding
    except Exception as e:
        console.print(f"[bold red]Error generating embedding:[/bold red] {str(e)}")
        raise

def rag_query(query, top_k=5, model="gpt-4o", db_path="./chunked_vector_db", embedding_model="text-embedding-3-small", return_raw_results=False):
    """Run RAG query using vector database and OpenAI"""
    # Initialize Chroma client
    client = chromadb.PersistentClient(path=db_path)
    
    # Get all collection names
    collections = client.list_collections()
    if not collections:
        raise ValueError(f"No collections found in database at {db_path}")
    
    # Try to get the book_chunks collection or use the first available collection
    try:
        collection = client.get_collection("book_chunks")
    except Exception as e:
        console.print(f"[yellow]Warning: Could not find 'book_chunks' collection.[/yellow]")
        collection_name = collections[0].name
        console.print(f"[yellow]Using collection: '{collection_name}' instead.[/yellow]")
        collection = client.get_collection(collection_name)
    
    # Get query embedding using the same model as was used for the database
    if not return_raw_results:
        console.print(f"[cyan]Generating query embedding with {embedding_model}[/cyan]")
    query_embedding = get_embedding(query, model=embedding_model)
    
    # Search for similar content
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"]
    )
    
    # Extract results
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]
    
    # Group by book title for better context organization
    book_chunks = defaultdict(list)
    for doc, meta, distance in zip(documents, metadatas, distances):
        book_title = meta.get("book_title", "Unknown Book")
        book_chunks[book_title].append({
            "content": doc,
            "chunk_index": meta.get("chunk_index", 0),
            "total_chunks": meta.get("total_chunks", 1),
            "relevance": 1 - distance
        })
    
    # If returning raw results, return here without formatting
    if return_raw_results:
        return {
            "query": query,
            "sources": book_chunks,
            "raw_results": results
        }
    
    # Display retrieved context in a table
    console.print("\n[bold cyan]Retrieved Context:[/bold cyan]")
    
    table = Table(title="Top Book Chunks")
    table.add_column("Book Title", style="green")
    table.add_column("Chunks", style="cyan")
    table.add_column("Relevance", style="yellow")
    
    for book_title, chunks in book_chunks.items():
        # Sort chunks by index
        chunks.sort(key=lambda x: x["chunk_index"])
        chunk_info = f"{len(chunks)}/{chunks[0]['total_chunks']} chunks"
        avg_relevance = sum(chunk["relevance"] for chunk in chunks) / len(chunks)
        table.add_row(book_title, chunk_info, f"{avg_relevance:.4f}")
    
    console.print(table)
    
    # Create context for OpenAI
    context_sections = []
    for book_title, chunks in book_chunks.items():
        # Sort chunks by index
        chunks.sort(key=lambda x: x["chunk_index"])
        book_content = "\n".join([chunk["content"] for chunk in chunks])
        context_sections.append(f"Book: {book_title}\nSummary: {book_content}")
    
    context_text = "\n\n" + "\n\n".join(context_sections)
    
    # Call OpenAI with context
    console.print(f"\n[bold yellow]Generating response with {model}...[/bold yellow]")
    response = openai.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a coaching assistant with expertise from book summaries. "
                                         "Provide insightful advice based on the book knowledge while citing your sources."},
            {"role": "user", "content": f"Context from books:\n{context_text}\n\nQuestion: {query}"}
        ]
    )
    
    # Display response
    console.print("\n[bold green]Response:[/bold green]")
    console.print(Panel(response.choices[0].message.content, border_style="blue"))
    
    # Return structured result
    return {
        "query": query,
        "sources": {book: [{"chunk_index": c["chunk_index"], "relevance": c["relevance"]} 
                          for c in chunks] 
                   for book, chunks in book_chunks.items()},
        "response": response.choices[0].message.content
    }

def main():
    parser = argparse.ArgumentParser(description="Query book knowledge base using chunked RAG")
    parser.add_argument("query", type=str, help="Your question or prompt")
    parser.add_argument("--top_k", type=int, default=5, help="Number of book chunks to retrieve")
    parser.add_argument("--model", type=str, default="gpt-4o", help="OpenAI model to use")
    parser.add_argument("--save", type=str, help="Save response to JSON file")
    parser.add_argument("--db_path", type=str, default="./chunked_vector_db", help="Path to vector database")
    parser.add_argument("--embedding_model", type=str, default="text-embedding-3-small", 
                      help="Embedding model to use (must match the one used to create the database)")
    
    args = parser.parse_args()
    
    try:
        # Check if API key is set
        if not openai.api_key:
            console.print("[bold red]Error:[/bold red] OPENAI_API_KEY environment variable not set")
            console.print("Set it using: export OPENAI_API_KEY='your-api-key'")
            return

        # Check if database path exists
        if not os.path.exists(args.db_path):
            console.print(f"[bold red]Error:[/bold red] Database path '{args.db_path}' does not exist")
            console.print("Please run fast_embed.py first to create the database")
            return

        response = rag_query(
            query=args.query, 
            top_k=args.top_k, 
            model=args.model, 
            db_path=args.db_path,
            embedding_model=args.embedding_model,
            return_raw_results=False
        )
        
        # Save response if requested
        if args.save:
            with open(args.save, 'w') as f:
                json.dump(response, f, indent=2)
            console.print(f"\nResponse saved to [bold]{args.save}[/bold]")
            
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {str(e)}")
        console.print("\n[bold yellow]Suggestion:[/bold yellow] Try running fast_embed.py first to create the vector database")
        console.print("Example: python fast_embed.py --input_dir San")

if __name__ == "__main__":
    main()