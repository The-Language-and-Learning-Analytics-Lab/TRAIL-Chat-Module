import sqlite3

# Connect to the same DB
conn = sqlite3.connect('chat_history.db')
cursor = conn.cursor()

# Sample chunks — replace with your real content later
chunks = [
    ("1", "Desert survival requires attention to hydration and heat."),
    ("2", "Climate change impacts ecosystems in complex ways."),
    ("3", "RAG allows AI to retrieve relevant context from external sources."),
    ("4", "FAISS is a library for fast vector similarity search."),
    ("5", "Use SQLite FTS5 for lightweight full-text search applications."),
]

cursor.executemany("INSERT INTO chunks (id, content) VALUES (?, ?);", chunks)

conn.commit()
conn.close()

print("Sample chunks inserted into FTS5 table.")
