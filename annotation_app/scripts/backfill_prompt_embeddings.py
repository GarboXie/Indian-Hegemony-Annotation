"""Rebuild missing vectors for current SQL annotations only."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sql_store import load_records
from prompt_similarity import upsert_prompt_embedding_for_record
for record in load_records():
    upsert_prompt_embedding_for_record(record)
print("Current SQL annotations indexed. No legacy data imported.")
