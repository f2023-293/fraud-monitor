"""Optional: load the synthetic data from the command line instead of the app button.

Usage:  DATABASE_URL="postgresql://..." python scripts/seed_database.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402

engine = db.make_engine(db.configured_url())
print("Database:", db.source_name(engine))
if db.tables_ready(engine):
    print("Data is already loaded. Nothing changed.")
else:
    db.load_synthetic_data(engine)
    print("Synthetic data loaded.")
