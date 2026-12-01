
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SCHEMA_FILE = BASE_DIR / "database" / "schema.sql"
DATABASE_FILE = BASE_DIR / "database" / "pmo.db"


def initialize_database():
    print("Initializing PMO database...")

    schema = SCHEMA_FILE.read_text(encoding="utf-8")

    with sqlite3.connect(DATABASE_FILE) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(schema)

        tables = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """).fetchall()

    print("\nDatabase created successfully!")
    print(f"Location: {DATABASE_FILE}")
    print("\nTables created:")

    for table in tables:
        print(f"  - {table[0]}")

    print(f"\nTotal tables: {len(tables)}")


if __name__ == "__main__":
    initialize_database()
