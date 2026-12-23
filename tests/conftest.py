import os

# Must run before src.database.db is imported, so tests never touch a real database
os.environ["DATABASE_URL"] = "sqlite://"
