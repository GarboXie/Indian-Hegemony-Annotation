"""Preview drafts are private SQL rows, not files."""
from config import SQL_DATA_DIR
from sql_store import save_draft, load_draft, delete_draft
DRAFT_DIR = SQL_DATA_DIR
