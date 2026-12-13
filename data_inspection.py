
import pandas as pd
import sqlite3
from pathlib import Path

# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "dataset"

# Load marketing requests
requests_path = DATA_DIR / "marketing_requests.csv"

requests = pd.read_csv(requests_path)

print("\n========== MARKETING REQUESTS ==========")

print("Total requests:", len(requests))

print("\nColumn names:")
print(requests.columns.tolist())

print("\nFirst 5 requests:")
print(requests.head())

# Inspect SQLite databases
print("\n========== DATABASE INSPECTION ==========")

for db_path in DATA_DIR.glob("*.sqlite"):

    print(f"\nDatabase: {db_path.name}")

    connection = sqlite3.connect(db_path)

    query = """
    SELECT name
    FROM sqlite_master
    WHERE type='table'
    ORDER BY name;
    """

    tables = pd.read_sql_query(query, connection)

    print("Tables:")
    print(tables)

    connection.close()

print("\nDataset inspection completed!")
