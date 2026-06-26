import os
import openai
import chromadb
import argparse
from rich.console import Console
from rich.panel import Panel

# Set your API key
openai.api_key = os.environ["OPENAI_API_KEY"]

console = Console()

def get_embedding(text):
    """Generate embedding for query text"""
    response = openai.embeddings.create(
        model="text-embedding-3-large",
        input=text
    )
    return response.data[0].embedding

def rag_query(query, top_k=3, model="gpt-4o"):
    """Run RAG query using vector database and OpenAI"""
    # Initialize Chroma client
    client = chromadb.PersistentClient(path="./vector_db")
    collection = client.get_collection("book_summaries")
    
    # Get query embedding
    query_embedding = get_embedding(query)
    
    # Search for similar content
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"]
    )
    
    # Extract results
    documents = results["documents"][0]
    titles = [meta["title"] for meta in results["metadatas"][0]]
    distances = results["distances"][0]
    
    # Display retrieved context
    console.print("\n[bold cyan]Retrieved Context:[/bold cyan]")
    for i, (title, distance) in enumerate(zip(titles, distances)):
        console.print(Panel(f"[bold]{title}[/bold]\nRelevance: {1-distance:.4f}", 
                          title=f"Book {i+1}",
                          border_style="green"))
    
    # Create context for OpenAI
    context_text = "\n\n".join([f"Book: {title}\nSummary: {doc}" 
                              for title, doc in zip(titles, documents)])
    
    # Call OpenAI with context
    console.print("\n[bold yellow]Generating response...[/bold yellow]")
    response = openai.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a coaching assistant with access to book summaries. "
                                         "Provide insightful advice based on the book knowledge while being clear about your sources."},
            {"role": "user", "content": f"Context from books:\n{context_text}\n\nQuestion: {query}"}
        ]
    )
    
    # Display response
    console.print("\n[bold green]Response:[/bold green]")
    console.print(Panel(response.choices[0].message.content, border_style="blue"))
    
    return {
        "query": query,
        "sources": [{"title": t, "relevance": 1-d} for t, d in zip(titles, distances)],
        "response": response.choices[0].message.content
    }

def main():
    parser = argparse.ArgumentParser(description="Query book knowledge base using RAG")
    parser.add_argument("query", type=str, help="Your question or prompt")
    parser.add_argument("--top_k", type=int, default=3, help="Number of book contexts to retrieve")
    parser.add_argument("--model", type=str, default="gpt-4o", help="OpenAI model to use")
    
    args = parser.parse_args()
    
    try:
        rag_query(args.query, args.top_k, args.model)
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")

if __name__ == "__main__":
    main()