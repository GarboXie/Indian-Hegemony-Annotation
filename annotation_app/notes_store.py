"""Private SQL notes keyed by exact username, without per-user filename collisions."""
from datetime import datetime
from config import SQL_DATA_DIR
from sql_store import connect, now

NOTES_DIR = SQL_DATA_DIR


def list_notes(username, limit=200):
    with connect() as conn:
        rows = conn.execute('SELECT id,prompt,state,created_at FROM notes WHERE username=? ORDER BY id DESC LIMIT ?',
                            (username,int(limit))).fetchall()
    notes = [dict(row) for row in rows]
    for note in notes:
        note['created_date'] = datetime.fromisoformat(note['created_at']).strftime('%d %b %Y')
    return notes


def save_note(username, prompt, state=''):
    prompt = str(prompt or '').strip()
    if not prompt:
        raise ValueError('Prompt cannot be empty.')
    with connect() as conn:
        conn.execute('INSERT INTO notes (username,prompt,state,created_at) VALUES (?,?,?,?)',
                     (username,prompt,state,now()))


def delete_note(username, note_id):
    with connect() as conn:
        return conn.execute('DELETE FROM notes WHERE username=? AND id=?',(username,note_id)).rowcount > 0
