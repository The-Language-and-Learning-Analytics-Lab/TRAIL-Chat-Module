import sqlite3

# Connect to your existing database
conn = sqlite3.connect('chat_history.db')
cursor = conn.cursor()

# Create the FTS5 virtual table
cursor.execute("CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(id, content);")

conn.commit()
conn.close()

print("FTS5 table 'chunks' created successfully.")
