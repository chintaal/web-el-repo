import os
import re

def get_directory():
    path = input("Enter the path to the directory: ").strip()
    if not os.path.isdir(path):
        print("Invalid directory. Please check the path and try again.")
        exit(1)
    return path

def is_binary_file(file_path):
    """Check if file is binary (to avoid processing binary files)"""
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            file.read(1024)
        return False
    except UnicodeDecodeError:
        return True

def replace_in_file(file_path):
    """Replace variants of 'shortform' with 'Coachpilot' in a file"""
    try:
        # Skip binary files
        if is_binary_file(file_path):
            return 0
            
        # Read file content
        with open(file_path, 'r', encoding='utf-8') as file:
            content = file.read()
        
        # Define the pattern to match (shortform with different capitalizations)
        pattern = re.compile(r'[Ss]hortform', re.IGNORECASE)
        
        # Count occurrences before replacement
        matches = pattern.findall(content)
        count = len(matches)
        
        if count > 0:
            # Replace all occurrences
            new_content = re.sub(pattern, 'Coachpilot', content)
            
            # Write back to file
            with open(file_path, 'w', encoding='utf-8') as file:
                file.write(new_content)
            
            print(f"Replaced {count} occurrences in {file_path}")
        
        return count
    except Exception as e:
        print(f"Error processing {file_path}: {e}")
        return 0

def process_directory(directory):
    """Process all files in directory and subdirectories"""
    total_replacements = 0
    files_processed = 0
    files_with_replacements = 0
    
    print(f"Processing directory: {directory}")
    
    for root, _, files in os.walk(directory):
        for filename in files:
            file_path = os.path.join(root, filename)
            replacements = replace_in_file(file_path)
            total_replacements += replacements
            files_processed += 1
            if replacements > 0:
                files_with_replacements += 1
    
    return total_replacements, files_processed, files_with_replacements

def main():
    directory = get_directory()
    print(f"Starting replacement process in: {directory}")
    total_replacements, files_processed, files_with_replacements = process_directory(directory)
    
    print("\nReplacement Summary:")
    print(f"Files processed: {files_processed}")
    print(f"Files with replacements: {files_with_replacements}")
    print(f"Total replacements: {total_replacements}")

if __name__ == "__main__":
    main()
