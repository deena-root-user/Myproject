import os
import sqlite3
import json
import requests
import argparse
import hashlib

DB_NAME = 'chat_database.db'

# ============================================
# Embedding Function
# ============================================
def get_ollama_embedding(text, model_name):
    ollama_url = "http://localhost:11434/api/embeddings"
    try:
        r = requests.post(
            ollama_url,
            json={"model": model_name, "prompt": text},
            timeout=120
        )
        if r.status_code == 200:
            return r.json().get("embedding", [])
    except Exception as e:
        print(f"[Embedding Error]: {e}")
    return []

# ============================================
# Hash helper (for deduplication)
# ============================================
def hash_text(text):
    return hashlib.md5(text.encode()).hexdigest()

# ============================================
# Database Init
# ============================================
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS vector_memory (
            memory_id INTEGER PRIMARY KEY AUTOINCREMENT,
            content_hash TEXT UNIQUE,
            chat_id TEXT,
            summary_text TEXT,
            raw_content TEXT,
            vector_data TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS graph_memory (
            graph_id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id TEXT,
            source_node TEXT,
            relation TEXT,
            target_node TEXT,
            UNIQUE(source_node, relation, target_node)
        )
    """)

    conn.commit()
    conn.close()

# ============================================
# Insert Vector Memory
# ============================================
def add_to_vector_memory(summary_text, model_name, raw_content=None):
    content_hash = hash_text(summary_text)

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    # Dedup check
    c.execute("SELECT 1 FROM vector_memory WHERE content_hash=?", (content_hash,))
    if c.fetchone():
        conn.close()
        return

    embedding = get_ollama_embedding(summary_text, model_name)
    if not embedding:
        conn.close()
        return

    vector_data = json.dumps(embedding)

    c.execute("""
        INSERT INTO vector_memory 
        (content_hash, chat_id, summary_text, raw_content, vector_data)
        VALUES (?, ?, ?, ?, ?)
    """, (content_hash, "CLI_IMPORT", summary_text, raw_content, vector_data))

    conn.commit()
    conn.close()

# ============================================
# Insert Graph Memory
# ============================================
def add_to_graph_memory(source, relation, target):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    try:
        c.execute("""
            INSERT OR IGNORE INTO graph_memory
            (chat_id, source_node, relation, target_node)
            VALUES (?, ?, ?, ?)
        """, ("CLI_IMPORT", source, relation, target))
    except:
        pass

    conn.commit()
    conn.close()

# ============================================
# Process Vector Files
# ============================================
def process_vector_file(file_path, model_name):
    print(f"\n[*] Processing Vector File: {os.path.basename(file_path)}")

    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read()

    if not content.strip():
        print("[-] Empty file skipped")
        return

    chunk_size = 4000
    chunks = [content[i:i+chunk_size] for i in range(0, len(content), chunk_size)]

    for i, chunk in enumerate(chunks):
        print(f"  [+] Ingesting chunk {i+1}/{len(chunks)}")

        summary = chunk[:300]
        add_to_vector_memory(summary, model_name, raw_content=chunk)

# ============================================
# Process Graph Relationships
# ============================================
def process_graph_relationships(file_path):
    print("\n[*] Importing Graph Relationships")

    with open(file_path, "r") as f:
        for line in f:
            line = line.strip()

            if not line:
                continue

            if "-->" not in line:
                continue

            try:
                left, target = line.split("-->")
                source, relation = left.split("--")

                source = source.strip()
                relation = relation.strip()
                target = target.strip()

                if source and relation and target:
                    add_to_graph_memory(source, relation, target)

            except:
                print(f"[!] Skipping malformed line: {line}")

# ============================================
# Main
# ============================================
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--path", required=True)
    parser.add_argument("--model", default="llama3")
    args = parser.parse_args()

    init_db()

    print("="*60)
    print(" PAXIS HYBRID RAG INGESTER (Final Version)")
    print("="*60)

    for root, dirs, files in os.walk(args.path):
        for file in files:

            full_path = os.path.join(root, file)

            # Graph file
            if file == "graph_relationships.txt":
                process_graph_relationships(full_path)
                continue

            # Vector training files
            if file.endswith(".txt") and file != "graph_relationships.txt":
                process_vector_file(full_path, args.model)

    print("\n[✓] Ingestion Completed Successfully")

# ============================================
if __name__ == "__main__":
    main()