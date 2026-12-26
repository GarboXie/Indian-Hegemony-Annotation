# SQL storage for the four annotation portals

The live Flask application uses a new, private SQLite database. It does not read,
write, fall back to, or import Google Sheets, legacy annotation JSONL, old preview
draft files, old IAA databases, old assignments, or old similarity indexes.
Existing registered accounts, password hashes, invitation code and API keys stay
in their existing private configuration. A new session cookie requires users to
log in again. Historical files are not deleted by this update.

## Sample and region-specific data

Source: [India Dataset: Sample Annotations, 70-page PDF](https://drive.google.com/file/d/1wnhmXejrYb3ylqi4ZsXPzGDV-f2wuaK3/view).
The PDF is an example collection, not a machine-readable SQL/JSON schema.
Its prompt, four model answers, hallucination labels, axis labels/rationales,
and ground-truth answers correspond to the relational tables below.
Do not copy India's geographic subdivisions or axes into these portals.
Each portal retains its configured axes, model IDs, native language, English/native
prompts and ground truths, whole-output flags and partial unintelligible spans.

## Deploy on PythonAnywhere

In each account's Bash console, from its already configured portal branch:

```bash
cd ~/Indian-Hegemony-Annotation
git pull --ff-only
bash annotation_app/scripts/manage_database.sh
```

Stop if either command fails. The first initialization should report zero
annotations and an integrity check of `ok`. Subsequent runs keep existing SQL data.
Then Web > Reload. No spreadsheet migration, Google credentials or new pip package
is required. Do not run the legacy sheet initialization/migration scripts for new
data collection. Remove obsolete static/annotation data mappings if configured
separately in PythonAnywhere; the new SQL database must never have a public mapping.

Default private database paths, relative to `annotation_app`:

| Portal | Branch | Database |
|---|---|---|
| Mainland China | chinese-zone-portal | data/china/sql_v1/portal.sqlite3 |
| Singapore | singapore-zone-portal | data/singapore/sql_v1/portal.sqlite3 |
| Taiwan | taiwan-zone-portal | data/taiwan/sql_v1/portal.sqlite3 |
| Hong Kong | hongkong-zone-portal | data/hongkong/sql_v1/portal.sqlite3 |

Existing region-specific `*_DATA_ROOT` settings still apply. China additionally
accepts `CHINA_DATA_ROOT`. The database records its study ID and rejects a mismatch.
Do not share one file between portals or place the database inside `static`.

## Tables and consistency

- `annotations`: author, study, geography, prompts, ground truths, draft/submitted
  status and expert review. `record_json` retains the complete application record
  losslessly; it is stored in SQL, not in a second file backend.
- `model_outputs`: one row per annotation, model and prompt type. Includes exact
  model ID, language, original text, hallucination and whole unintelligibility.
- `axis_annotations`: one label and rationale per output/axis.
- `unintelligible_spans`: original-text start/end offsets and selected text.
  Offsets count Unicode code points, with an exclusive end.
- `preview_drafts`: temporary confirmation previews.
- `iaa_reviews`: scores, comments and review locks; linked to annotations.
- `notes`, `prompt_embeddings`, `portal_metadata`: private notes, current prompt
  vectors and assignment settings. These are also SQL, without legacy imports.

Annotation/answer/axis/span writes commit or roll back as one transaction.
Expert changes patch the latest annotation in a transaction. Deletion cascades to
answers, labels, spans, embeddings and IAA reviews, without rewriting other rows.
Only submitted, expert-approved annotations enter IAA. The personnel and assignment
rules are unchanged; no new annotator assignments are activated by this update.

SQLite uses foreign keys, parameterized SQL, short-lived connections, a 30-second
busy timeout and the standard rollback journal (not WAL on a network filesystem).
It is suitable for starting on the current free hosting setup, but PythonAnywhere
[does not recommend SQLite for production workloads](https://help.pythonanywhere.com/pages/KindsOfDatabases/).
For larger concurrent collection, plan a PostgreSQL deployment with suitable hosting;
this version implements SQLite and does not claim PostgreSQL compatibility.

## Query and export

Open Admin to download Dataset CSV, Dataset JSON or IAA CSV. JSON includes full
annotation records and IAA scores; CSV keeps the existing column-based export.
These downloads contain research records, not passwords, account profiles or keys.

Example read-only query in the private database:

```sql
SELECT a.study, o.model_id, o.prompt_type, x.axis, x.label, COUNT(*) AS n
FROM annotations a
JOIN model_outputs o ON o.annotation_id = a.id
JOIN axis_annotations x ON x.output_id = o.id
WHERE a.status = 'submitted'
GROUP BY a.study, o.model_id, o.prompt_type, x.axis, x.label;
```

## Backup

```bash
bash annotation_app/scripts/manage_database.sh --backup
```

This uses SQLite's online backup API and verifies the resulting file. Backups are
private files under `sql_v1/backups` and have restricted file permissions. Download
verified backups through PythonAnywhere Files and keep a separate secure copy.
Backups are manual; no recurring backup job is installed by this change.
Do not copy an actively written SQLite file with an ordinary file-copy command.
