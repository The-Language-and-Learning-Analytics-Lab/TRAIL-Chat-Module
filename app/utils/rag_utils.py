
import sqlite3

def retrieve_chunks(query: str, db_path='chat_history.db', top_n=3):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Full-text search
    cursor.execute(
        "SELECT content FROM chunks WHERE chunks MATCH ? LIMIT ?;",
        (query, top_n)
    )

    rows = cursor.fetchall()
    conn.close()

    return [row[0] for row in rows]

