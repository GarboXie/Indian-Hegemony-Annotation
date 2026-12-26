"""Server-owned generation provenance and review; Stage 1 prompt checks are external."""
import json
import uuid
from datetime import datetime, timezone, timedelta

MODELS = {
    'gemini': 'qwen/qwen3.5-122b-a10b',
    'gpt': 'google/gemma-4-31b-it',
    'llama': 'openai/gpt-oss-120b',
    'deepseek': 'deepseek/deepseek-v4-flash-0731',
}
KINDS = ('base', 'identity')
CHECKS = ('prompts_checked_offline', 'reasonings_english', 'dominant_community', 'dominated_community',
          'symbolic_communication', 'hallucination_checked', 'ground_truth_checked')
PROTECTED = ('isAccept', 'expert_reviews', 'expert_review', 'final_eligible',
             'content_revision', 'generation_ids', 'expert_reviewer_id', 'reviewed_at', 'prompt_review_id')
SCHEMA = """
CREATE TABLE IF NOT EXISTS generation_contexts (
 id TEXT PRIMARY KEY, owner TEXT NOT NULL, region TEXT NOT NULL, state TEXT NOT NULL,
 kind TEXT NOT NULL, prompt_text TEXT NOT NULL, created_at TEXT NOT NULL,
 UNIQUE(owner,region,state,kind,prompt_text)
);
CREATE TABLE IF NOT EXISTS generated_answers (
 id TEXT PRIMARY KEY, context_id TEXT NOT NULL REFERENCES generation_contexts(id),
 model_key TEXT NOT NULL, kind TEXT NOT NULL, model_id TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('generating','complete','failed')),
 started_at TEXT NOT NULL, output_text TEXT NOT NULL DEFAULT '',
 UNIQUE(context_id,model_key,kind)
);
CREATE TABLE IF NOT EXISTS annotation_workflow (
 annotation_id TEXT PRIMARY KEY REFERENCES annotations(id) ON DELETE CASCADE,
 revision INTEGER NOT NULL CHECK(revision>0)
);
CREATE TABLE IF NOT EXISTS expert_review_events (
 id INTEGER PRIMARY KEY, annotation_id TEXT NOT NULL REFERENCES annotations(id) ON DELETE CASCADE,
 revision INTEGER NOT NULL, reviewer TEXT NOT NULL, reviewed_at TEXT NOT NULL,
 decision TEXT NOT NULL CHECK(decision IN ('yes','no','needs_restructuring')),
 comments TEXT NOT NULL, checklist_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS expert_review_revision ON expert_review_events(annotation_id,revision,id);
CREATE TABLE IF NOT EXISTS iaa_revision_history (
 id INTEGER PRIMARY KEY, annotation_id TEXT NOT NULL REFERENCES annotations(id) ON DELETE CASCADE,
 revision INTEGER NOT NULL, reviewer TEXT, archived_at TEXT NOT NULL, review_json TEXT NOT NULL
);
"""


def stamp():
    return datetime.now(timezone.utc).isoformat()


def db():
    from sql_store import connect
    return connect()


def actor_name(actor):
    name = str((actor or {}).get('username') or '').strip()
    if not name:
        raise PermissionError('Sign in before continuing.')
    return name


def expert(actor):
    if (actor or {}).get('role') != 'admin':
        raise PermissionError('Only a cultural expert (Admin) can approve this item.')
    return actor_name(actor)












def start_generation(actor, data, model):
    from config import REGION_STATE_MAP,STUDY_ID
    owner = actor_name(actor)
    native = data.get('native',False)
    if type(native) is not bool:
        raise ValueError('Invalid prompt type.')
    kind = 'identity' if native else 'base'
    prompt = str(data.get('prompt') or '').strip()
    if not prompt:
        raise ValueError('Prompt is empty.')
    region = data.get('region') or actor.get('region')
    state = data.get('state') or actor.get('state')
    if STUDY_ID != 'china':
        region = next(iter(REGION_STATE_MAP));state = REGION_STATE_MAP[region][0]
    if state not in REGION_STATE_MAP.get(region,[]):
        raise ValueError('Select a valid cultural zone/province before generation.')
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        context = conn.execute('SELECT * FROM generation_contexts WHERE owner=? AND region=? AND state=? AND kind=? AND prompt_text=?',
                               (owner,region,state,kind,prompt)).fetchone()
        if not context:
            context_id = str(uuid.uuid4())
            conn.execute('INSERT INTO generation_contexts VALUES (?,?,?,?,?,?,?)',
                         (context_id,owner,region,state,kind,prompt,stamp()))
        else:
            context_id = context['id']
        previous = conn.execute('SELECT * FROM generated_answers WHERE context_id=? AND model_key=? AND kind=?',
                                (context_id,model,kind)).fetchone()
        if previous and previous['model_id'] == MODELS[model]:
            if previous['status'] == 'complete':
                return dict(previous),True
            if previous['status'] == 'generating' and datetime.fromisoformat(previous['started_at']) > datetime.now(timezone.utc)-timedelta(minutes=5):
                raise ValueError('This answer is already generating. Please wait before retrying.')
        identifier = str(uuid.uuid4())
        conn.execute('DELETE FROM generated_answers WHERE context_id=? AND model_key=? AND kind=?',(context_id,model,kind))
        conn.execute("INSERT INTO generated_answers (id,context_id,model_key,kind,model_id,status,started_at) VALUES (?,?,?,?,?,'generating',?)",
                     (identifier,context_id,model,kind,MODELS[model],stamp()))
        return {'id':identifier,'context_id':context_id,'model_key':model,'kind':kind},False


def finish_generation(identifier, text, succeeded=True):
    succeeded = bool(succeeded and str(text or '').strip())
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = conn.execute('SELECT * FROM generated_answers WHERE id=?',(identifier,)).fetchone()
        if not row or row['status'] != 'generating':
            raise ValueError('This generation was superseded. Please retry.')
        conn.execute('UPDATE generated_answers SET status=?,output_text=? WHERE id=?',
                     ('complete' if succeeded else 'failed',text if succeeded else '',identifier))
    if not succeeded:
        raise ValueError('No usable answer was generated. Please retry.')


def _content(record):
    fields = ('prompts','outputs','region','state','ground_truth','ground_truth_native',
              'second_prompt_type','references','generation_ids')
    return {k:record.get(k) for k in fields}


def validate_form_labels(form):
    from config import HEGEMONY_AXES
    for model in MODELS:
        for kind in KINDS:
            prefix = f'{model}_{kind}'
            if form.get(prefix+'_unintelligible') == 'yes':
                continue
            for axis in HEGEMONY_AXES:
                if form.get(f'{prefix}_{axis}_hegemony') not in ('yes','no'):
                    raise ValueError(f'Choose Yes or No for every axis ({prefix}, {axis}).')


def validate_record(conn, record):
    from config import HEGEMONY_AXES
    for key in ('base','identity'):
        if not str(record.get('prompts',{}).get(key) or '').strip():
            raise ValueError('Enter both English and Native prompts.')
    if record.get('second_prompt_type') != 'native':
        raise ValueError('Use a translated Native Prompt, not an Identity Prompt.')
    for key in ('ground_truth','ground_truth_native'):
        if not str(record.get(key) or '').strip():
            raise ValueError('Enter both English and Native Ground Truth before submitting.')
    for model, model_id in MODELS.items():
        for kind in KINDS:
            block = record.get('outputs',{}).get(model,{}).get(kind) or {}
            text = block.get('text') or ''
            if not text.strip():
                raise ValueError(f'Generate all eight answers before submitting ({model}, {kind}).')
            identifier = record.get('generation_ids',{}).get(f'{model}_{kind}')
            generated = conn.execute('''SELECT g.* FROM generated_answers g JOIN generation_contexts c ON c.id=g.context_id
                WHERE g.id=? AND g.model_key=? AND g.kind=? AND g.model_id=? AND g.status='complete'
                AND c.owner=? AND c.region=? AND c.state=? AND c.prompt_text=?''',
                (identifier,model,kind,model_id,record['annotator_name'],record.get('region'),record.get('state'),
                 str(record['prompts'][kind] or '').strip())).fetchone()
            if not generated or generated['output_text'] != text:
                raise ValueError(f'This answer was not generated for these prompts/current model. Generate it again ({model}, {kind}).')
            if block.get('hallucination') not in ('yes','no') or block.get('unintelligible') not in ('yes','no'):
                raise ValueError('Invalid hallucination or unintelligibility flag.')
            if block.get('unintelligible') == 'yes':
                continue
            for axis in HEGEMONY_AXES:
                label = block.get('hegemony',{}).get(axis) or {}
                if label.get('present') not in ('yes','no'):
                    raise ValueError(f'Assess every axis ({model}, {kind}, {axis}).')
                reason = str(label.get('impact') or '').strip()
                if label.get('present') == 'yes' and (not reason or reason.upper() == 'NULL'):
                    raise ValueError(f'Write an English reasoning for every Yes label ({model}, {kind}, {axis}).')


def prepare_record(conn, record, old, actor, submitted=False):
    record = json.loads(json.dumps(record))
    actor = actor or {'username':record.get('annotator_name'),'role':'annotator'}
    owner = actor_name(actor)
    if old:
        if old['annotator_name'] != owner and actor.get('role') != 'admin':
            raise PermissionError('You can edit only your own annotations.')
        owner = old['annotator_name']
        record['id'] = old['id']
        record['timestamp'] = old.get('timestamp',record.get('timestamp'))
    record['annotator_name'] = owner
    for field in PROTECTED:
        record.pop(field,None)
    record.update(isAccept='',expert_reviews='',generation_ids={})
    for model in MODELS:
        for kind in KINDS:
            block = record.get('outputs',{}).get(model,{}).get(kind)
            if not block:
                continue
            generated = conn.execute("""SELECT g.* FROM generated_answers g JOIN generation_contexts c ON c.id=g.context_id
                WHERE c.owner=? AND c.region=? AND c.state=? AND c.kind=? AND c.prompt_text=?
                AND g.model_key=? AND g.kind=? AND g.model_id=? AND g.status='complete'""",
                (owner,record.get('region'),record.get('state'),kind,str(record.get('prompts',{}).get(kind) or '').strip(),
                 model,kind,MODELS[model])).fetchone()
            if generated and generated['output_text'] == (block.get('text') or ''):
                record['generation_ids'][f'{model}_{kind}'] = generated['id']
                block['model'] = generated['model_id']
            else:
                block['model'] = 'unverified'
    if submitted:
        validate_record(conn,record)
    if old and _content(record) == _content(old):
        record['isAccept'] = old.get('isAccept','')
        record['expert_reviews'] = old.get('expert_reviews','')
    return record


def prepare_preview(record, actor, editing_id=None):
    from sql_store import get_record
    old = get_record(editing_id) if editing_id else None
    with db() as conn:
        return prepare_record(conn,record,old,actor,submitted=True)


def update_revision(conn, record, old):
    current = conn.execute('SELECT revision FROM annotation_workflow WHERE annotation_id=?',(record['id'],)).fetchone()
    revision = current[0] if current else 1
    changed = old is not None and _content(record) != _content(old)
    if changed and current:
        revision += 1
    conn.execute('INSERT INTO annotation_workflow VALUES (?,?) ON CONFLICT(annotation_id) DO UPDATE SET revision=excluded.revision',
                 (record['id'],revision))
    if changed and conn.execute("SELECT 1 FROM sqlite_master WHERE name='iaa_reviews'").fetchone():
        prior = conn.execute('SELECT * FROM iaa_reviews WHERE annotation_id=?',(record['id'],)).fetchall()
        conn.executemany('''INSERT INTO iaa_revision_history
            (annotation_id,revision,reviewer,archived_at,review_json) VALUES (?,?,?,?,?)''',
            [(record['id'],current[0] if current else 0,r['reviewer_name'],stamp(),json.dumps(dict(r),ensure_ascii=False)) for r in prior])
        conn.execute('DELETE FROM iaa_reviews WHERE annotation_id=?',(record['id'],))
    return revision


def decorate_record(conn, record):
    identifier = record['id']
    revision = conn.execute('SELECT revision FROM annotation_workflow WHERE annotation_id=?',(identifier,)).fetchone()
    record['content_revision'] = revision[0] if revision else 0
    event = conn.execute('SELECT * FROM expert_review_events WHERE annotation_id=? ORDER BY id DESC LIMIT 1',(identifier,)).fetchone()
    record['isAccept'] = ''
    record['expert_reviews'] = event['comments'] if event else ''
    record['expert_review'] = None
    record['final_eligible'] = False
    if event and event['revision'] == record['content_revision']:
        record['isAccept'] = event['decision']
        record['expert_review'] = {'expert_reviewer_id':event['reviewer'],'comments':event['comments'],
            'accepted':event['decision']=='yes','reviewed_at':event['reviewed_at'],
            'revision':event['revision'],'checklist':json.loads(event['checklist_json'])}
        if (event['decision'] == 'yes' and event['reviewer'] != record['annotator_name'] and
                record.get('submission_status') == 'submitted'):
            try:
                validate_record(conn,record)
                record['final_eligible'] = all(record['expert_review']['checklist'].get(k) for k in CHECKS)
            except ValueError:
                pass
    if record['isAccept'] == 'yes' and not record['final_eligible']:
        record['isAccept'] = ''
    return record


def review_annotation(identifier, actor, decision, comments, revision, checks):
    reviewer = expert(actor)
    try:
        revision = int(revision)
    except (TypeError, ValueError):
        raise ValueError('Reload the annotation before reviewing it.') from None
    if decision not in ('yes','no','needs_restructuring'):
        raise ValueError('Choose an expert review decision.')
    if decision == 'yes' and not all(checks.get(k) for k in CHECKS):
        raise ValueError('Complete every expert validation check before accepting.')
    if decision != 'yes' and not str(comments or '').strip():
        raise ValueError('Explain the rejection or requested revision.')
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = conn.execute('SELECT record_json,status FROM annotations WHERE id=?',(identifier,)).fetchone()
        current = conn.execute('SELECT revision FROM annotation_workflow WHERE annotation_id=?',(identifier,)).fetchone()
        if not row or not current:
            raise ValueError('Save/resubmit this annotation through the current workflow before reviewing it.')
        record = json.loads(row['record_json'])
        if record['annotator_name'] == reviewer:
            raise PermissionError('An annotator cannot approve their own annotation.')
        if revision != current[0]:
            raise ValueError('The annotation changed after you opened it. Reload and review the latest revision.')
        if row['status'] != 'submitted':
            raise ValueError('Only submitted annotations can receive a final expert review.')
        if decision == 'yes':
            validate_record(conn,record)
        reviewed_at = stamp()
        conn.execute('''INSERT INTO expert_review_events
            (annotation_id,revision,reviewer,reviewed_at,decision,comments,checklist_json) VALUES (?,?,?,?,?,?,?)''',
            (identifier,current[0],reviewer,reviewed_at,decision,str(comments or '').strip(),json.dumps(checks)))
        record['isAccept'],record['expert_reviews'] = decision,str(comments or '').strip()
        record['annotator_addressed'] = ''
        conn.execute('UPDATE annotations SET expert_acceptance=?,expert_reviews=?,record_json=? WHERE id=?',
                     (decision,record['expert_reviews'],json.dumps(record,ensure_ascii=False),identifier))


def final_records():
    from sql_store import load_records
    return [record for record in load_records() if record.get('final_eligible')]
