import os
import tiktoken

def get_books_directory():
    path = input("Enter the path to the directory containing the books: ").strip()
    if not os.path.isdir(path):
        print("Invalid directory. Please check the path and try again.")
        exit(1)
    return path

def count_tokens_in_directory(directory):
    tokenizer = tiktoken.get_encoding("cl100k_base")
    total_tokens = 0
    file_token_counts = {}
    processed_files = 0
    supported_extensions = ['.txt', '.md', '.json', '.csv', '.py', '.js', '.html', '.xml']
    
    print(f"Searching for files in {directory}...")
    
    for root, _, files in os.walk(directory):
        for filename in files:
            file_ext = os.path.splitext(filename)[1].lower()
            filepath = os.path.join(root, filename)
            
            if file_ext in supported_extensions or not file_ext:  # Include files with no extension too
                try:
                    print(f"Processing {filename}...")
                    with open(filepath, "r", encoding="utf-8") as f:
                        text = f.read()
                        tokens = tokenizer.encode(text)
                        token_count = len(tokens)
                        total_tokens += token_count
                        file_token_counts[filename] = token_count
                        processed_files += 1
                except Exception as e:
                    print(f"Error reading {filepath}: {e}")
    
    if processed_files == 0:
        print(f"Warning: No files were processed. Check if the directory '{directory}' contains text files.")
        print(f"Supported extensions: {', '.join(supported_extensions)}")
        print(f"Files found in directory: {[f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f))][:10]}")

    return total_tokens, file_token_counts

def calculate_cost(tokens, rate_per_1000=0.00013):
    return (tokens / 1000) * rate_per_1000

def main():
    directory = get_books_directory()
    print("\nCounting tokens, please wait...\n")
    total_tokens, file_token_counts = count_tokens_in_directory(directory)
    total_cost = calculate_cost(total_tokens)

    print(f"✅ Total tokens across all books: {total_tokens}")
    print(f"💵 Estimated embedding cost: ${total_cost:.4f}")

    print("\n📚 Top 5 largest books by tokens:")
    for fname, tks in sorted(file_token_counts.items(), key=lambda x: -x[1])[:5]:
        print(f"{fname}: {tks} tokens")

if __name__ == "__main__":
    main()
