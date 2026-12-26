"""Private, transactional SQLite storage. Never imports legacy files or Sheets."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import sqlite3
import uuid

from config import DATABASE_PATH, STUDY_ID, NATIVE_LANGUAGE_CODE
from quality_spans import normalize_spans

SCHEMA = '''
CREATE TABLE IF NOT EXISTS database_info (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS annotations (
 id TEXT PRIMARY KEY, study TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 annotator_name TEXT NOT NULL, region TEXT, state TEXT,
 base_prompt TEXT, native_prompt TEXT, ground_truth TEXT, ground_truth_native TEXT,
 second_prompt_type TEXT, status TEXT NOT NULL CHECK(status IN ('draft','submitted')),
 expert_acceptance TEXT, expert_reviews TEXT, record_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS annotations_author ON annotations(annotator_name, created_at);
CREATE INDEX IF NOT EXISTS annotations_review ON annotations(status, expert_acceptance, state);
CREATE TABLE IF NOT EXISTS model_outputs (
 id INTEGER PRIMARY KEY, annotation_id TEXT NOT NULL REFERENCES annotations(id) ON DELETE CASCADE,
 model_key TEXT NOT NULL, model_id TEXT NOT NULL, prompt_type TEXT NOT NULL,
 language TEXT NOT NULL, output_text TEXT NOT NULL,
 hallucination INTEGER NOT NULL CHECK(hallucination IN (0,1)),
 unintelligible INTEGER NOT NULL CHECK(unintelligible IN (0,1)),
 UNIQUE(annotation_id, model_key, prompt_type)
);
CREATE INDEX IF NOT EXISTS outputs_model ON model_outputs(model_id, prompt_type);
CREATE TABLE IF NOT EXISTS axis_annotations (
 output_id INTEGER NOT NULL REFERENCES model_outputs(id) ON DELETE CASCADE,
 axis TEXT NOT NULL, label TEXT NOT NULL CHECK(label IN ('yes','no')),
 rationale TEXT NOT NULL, PRIMARY KEY(output_id, axis)
);
CREATE INDEX IF NOT EXISTS axes_label ON axis_annotations(axis, label);
CREATE TABLE IF NOT EXISTS unintelligible_spans (
 output_id INTEGER NOT NULL REFERENCES model_outputs(id) ON DELETE CASCADE,
 start_offset INTEGER NOT NULL, end_offset INTEGER NOT NULL, selected_text TEXT NOT NULL,
 CHECK(start_offset >= 0 AND end_offset > start_offset), PRIMARY KEY(output_id, start_offset, end_offset)
);
CREATE TABLE IF NOT EXISTS preview_drafts (id TEXT PRIMARY KEY, record_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS portal_metadata (key TEXT PRIMARY KEY, value_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS prompt_embeddings (
 annotation_id TEXT PRIMARY KEY REFERENCES annotations(id) ON DELETE CASCADE,
 state TEXT NOT NULL, base_prompt TEXT NOT NULL, embedding_json TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (
 id INTEGER PRIMARY KEY, username TEXT NOT NULL, prompt TEXT NOT NULL, state TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS notes_owner ON notes(username, id);
'''


from review_workflow import SCHEMA as WORKFLOW_SCHEMA
SCHEMA += WORKFLOW_SCHEMA


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect():
    # DELETE journal is intentional: WAL requires filesystem features that are
    # unsuitable for network-mounted home directories on the hosting platform.
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    DATABASE_PATH.touch(mode=0o600, exist_ok=True)
    DATABASE_PATH.chmod(0o600)
    conn = sqlite3.connect(DATABASE_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA busy_timeout=30000')
        conn.executescript(SCHEMA)
        conn.execute("INSERT OR IGNORE INTO database_info VALUES ('study', ?)", (STUDY_ID,))
        conn.execute("INSERT OR IGNORE INTO database_info VALUES ('schema_version', '1')")
        study = conn.execute("SELECT value FROM database_info WHERE key='study'").fetchone()[0]
        version = conn.execute("SELECT value FROM database_info WHERE key='schema_version'").fetchone()[0]
        if study != STUDY_ID or version != '1':
            raise RuntimeError('Database study/schema mismatch. Refusing to use this database.')
        conn.commit()
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_database():
    with connect() as conn:
        return conn.execute('PRAGMA integrity_check').fetchone()[0]


def load_records():
    from review_workflow import decorate_record
    with connect() as conn:
        rows = conn.execute('SELECT record_json FROM annotations ORDER BY created_at,id').fetchall()
        return [decorate_record(conn,json.loads(row[0])) for row in rows]


def get_record(annotation_id):
    from review_workflow import decorate_record
    with connect() as conn:
        row = conn.execute('SELECT record_json FROM annotations WHERE id=?',(annotation_id,)).fetchone()
        return decorate_record(conn,json.loads(row[0])) if row else None


def _write_record(conn, record, status):
    record = json.loads(json.dumps(record))
    record['submission_status'] = status
    for variants in record.get('outputs', {}).values():
        for output in variants.values():
            if output:
                output['unintelligible_spans'] = normalize_spans(output.get('text'), output.get('unintelligible_spans'))
    identifier = str(record.get('id') or '').strip()
    if not identifier or not record.get('annotator_name'):
        raise ValueError('Annotation ID and annotator name are required.')
    prompts = record.get('prompts') or {}
    stamp = now()
    conn.execute('''INSERT INTO annotations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET updated_at=excluded.updated_at,
        annotator_name=excluded.annotator_name, region=excluded.region, state=excluded.state,
        base_prompt=excluded.base_prompt, native_prompt=excluded.native_prompt,
        ground_truth=excluded.ground_truth, ground_truth_native=excluded.ground_truth_native,
        second_prompt_type=excluded.second_prompt_type, status=excluded.status,
        expert_acceptance=excluded.expert_acceptance, expert_reviews=excluded.expert_reviews,
        record_json=excluded.record_json''', (
            identifier, STUDY_ID, record.get('timestamp') or stamp, stamp,
            record['annotator_name'], record.get('region',''), record.get('state',''),
            prompts.get('base',''), prompts.get('identity',''), record.get('ground_truth',''),
            record.get('ground_truth_native',''), record.get('second_prompt_type','native'), status,
            record.get('isAccept',''), record.get('expert_reviews',''),
            json.dumps(record, ensure_ascii=False)))
    conn.execute('DELETE FROM model_outputs WHERE annotation_id=?', (identifier,))
    mapping = record.get('model_mapping') or {}
    for model_key, variants in record.get('outputs',{}).items():
        for kind, output in variants.items():
            if not output:
                continue
            text = output.get('text') or ''
            spans = normalize_spans(text, output.get('unintelligible_spans'))
            prompt_type = 'base' if kind == 'base' else record.get('second_prompt_type','native')
            model_id = output.get('model') or mapping.get(model_key,{}).get('model') or model_key
            output_id = conn.execute('''INSERT INTO model_outputs
                (annotation_id,model_key,model_id,prompt_type,language,output_text,hallucination,unintelligible)
                VALUES (?,?,?,?,?,?,?,?)''', (identifier, model_key, model_id, prompt_type,
                    'English' if kind == 'base' else NATIVE_LANGUAGE_CODE, text,
                    int(output.get('hallucination') == 'yes'), int(output.get('unintelligible') == 'yes'))).lastrowid
            for axis, label in output.get('hegemony',{}).items():
                conn.execute('INSERT INTO axis_annotations VALUES (?,?,?,?)',
                    (output_id, axis, label.get('present','no'), label.get('impact','') or ''))
            conn.executemany('INSERT INTO unintelligible_spans VALUES (?,?,?,?)',
                [(output_id,s['start'],s['end'],s['text']) for s in spans])
    # A changed prompt must not keep a stale similarity vector.
    conn.execute('DELETE FROM prompt_embeddings WHERE annotation_id=? AND (base_prompt<>? OR state<>?)',
                 (identifier, prompts.get('base') or '', record.get('state') or ''))
    return record


def persist_record(record, editing_id=None, submitted=False, actor=None):
    from review_workflow import prepare_record,decorate_record,update_revision,_content
    with connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        existing = conn.execute('SELECT record_json,status FROM annotations WHERE id=?',
                                (editing_id or record['id'],)).fetchone()
        old = decorate_record(conn,json.loads(existing['record_json'])) if existing else None
        prepared = prepare_record(conn,record,old,actor,submitted=submitted)
        changed = old is not None and _content(prepared) != _content(old)
        status = 'submitted' if submitted else (existing['status'] if existing and not changed else 'draft')
        saved = _write_record(conn,prepared,status)
        update_revision(conn,saved,old)
        return saved['id'],'updated' if existing else 'created'


def patch_record_fields(annotation_id, changes):
    allowed = {'annotator_addressed'}
    if not set(changes) <= allowed:
        raise PermissionError('Expert review fields can only be set through an authorized expert review.')
    with connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = conn.execute('SELECT record_json,status FROM annotations WHERE id=?', (annotation_id,)).fetchone()
        if not row:
            raise ValueError('Annotation not found.')
        record = json.loads(row['record_json'])
        record.update(changes)
        _write_record(conn, record, row['status'])


def delete_records(identifiers):
    with connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        for identifier in identifiers:
            conn.execute('DELETE FROM annotations WHERE id=?', (identifier,))


def save_draft(record):
    identifier = str(uuid.uuid4())
    with connect() as conn:
        conn.execute('INSERT INTO preview_drafts VALUES (?,?)', (identifier,json.dumps(record,ensure_ascii=False)))
    return identifier


def load_draft(identifier):
    with connect() as conn:
        row = conn.execute('SELECT record_json FROM preview_drafts WHERE id=?', (identifier,)).fetchone()
    return json.loads(row[0]) if row else None


def delete_draft(identifier):
    with connect() as conn:
        conn.execute('DELETE FROM preview_drafts WHERE id=?', (identifier,))


def get_metadata(key, default=None):
    with connect() as conn:
        row = conn.execute('SELECT value_json FROM portal_metadata WHERE key=?', (key,)).fetchone()
    return json.loads(row[0]) if row else default


def set_metadata(key, value):
    with connect() as conn:
        conn.execute('INSERT INTO portal_metadata VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json',
                     (key,json.dumps(value,ensure_ascii=False)))


def load_embeddings():
    with connect() as conn:
        rows = conn.execute('SELECT * FROM prompt_embeddings').fetchall()
    return {'version':1, 'items': {r['annotation_id']: {
        'annotation_id':r['annotation_id'], 'state':r['state'], 'base_prompt':r['base_prompt'],
        'embedding':json.loads(r['embedding_json']), 'updated_at':r['updated_at']} for r in rows}}


def upsert_embedding(annotation_id, state, prompt, vector):
    with connect() as conn:
        # The annotation may have been edited/deleted while the API was running.
        row = conn.execute('SELECT base_prompt,state FROM annotations WHERE id=?',(annotation_id,)).fetchone()
        if not row or (row['base_prompt'] or '') != prompt or (row['state'] or '') != state:
            return
        conn.execute('''INSERT INTO prompt_embeddings VALUES (?,?,?,?,?) ON CONFLICT(annotation_id)
            DO UPDATE SET state=excluded.state, base_prompt=excluded.base_prompt,
            embedding_json=excluded.embedding_json, updated_at=excluded.updated_at''',
            (annotation_id,state,prompt,json.dumps(vector),now()))


def remove_embedding(annotation_id):
    with connect() as conn:
        conn.execute('DELETE FROM prompt_embeddings WHERE annotation_id=?',(annotation_id,))


def backup_database(path):
    if path.resolve() == DATABASE_PATH.resolve():
        raise ValueError('Backup destination must differ from the live database.')
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.touch(mode=0o600, exist_ok=False)
    with connect() as source:
        target = sqlite3.connect(path)
        try:
            source.backup(target)
            if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise RuntimeError('Database backup failed verification.')
        finally:
            target.close()
    path.chmod(0o600)
