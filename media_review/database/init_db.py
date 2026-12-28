from pathlib import Path
from media_review.database.connection import get_connection

def initialize_database():
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with get_connection() as conn:
        conn.executescript(schema)
