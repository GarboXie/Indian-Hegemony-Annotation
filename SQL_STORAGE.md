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


## Reviewed collection workflow (DeepSeek 0731)

Stage 1 prompt checking remains in the team's Google Sheet. There is no duplicate
prompt approval screen or generation gate in this portal. Annotators can use
Generate directly after their team has checked the prompts externally.
The website still stores annotation/review data only in SQL; it does not read,
write, or automatically verify the external prompt-check Sheet.

1. Use externally checked prompts and Generate both answers for all four models.
   Responses and exact model IDs are captured server-side. A repeated completed
   request for the same user, cultural zone, prompt, model and language returns
   the saved answer without another API call. Failed requests can be retried.
2. Save Draft remains available for incomplete work. Formal preview and confirmation
   require both prompts, both ground truths, all eight server-generated answers,
   and an English reasoning for every Yes label. Whole-output Unintelligible skips
   axis scoring; partial marks do not skip the remaining response's assessment.
3. A cultural expert uses the existing Admin account > Load > Expert Review.
   Acceptance requires a Stage 1 check confirmation plus the English reasoning,
   three-pillar, hallucination and ground-truth checklist. An optional Sheet link
   or row reference can be recorded. Reviewer identity comes from the signed-in
   account, never from the submitted form. Self-review is refused.
4. Editing prompts, answers, labels, rationales, ground truths or references creates
   a new content revision and clears current acceptance. Stale review forms are
   refused. IAA reviews of changed content are invalidated. An unchanged save
   keeps its approval. Formal review applies only to submitted records.
5. Admin > Final Dataset JSON / CSV exports only current, submitted, expert-approved,
   valid records. Raw working data CSV/JSON remains available separately and includes
   drafts/unapproved work. Do not upload raw working exports as the final dataset.

Final JSON maps to the supplied Dataset_Format_Updated.json field structure:
annotator_id, country/zone/state, base_prompt/translated_base_prompt,
models.open_model_1..4.base/translated_base, labels/reasons, both ground truths,
references and expert_review. Local country labels follow the four study portal
names and do not infer extra subdivisions. Local configured axes are preserved.
Final CSV flattens these same fields with underscore-separated names; nested span
lists are JSON cell values. Unassigned predicted_domain / predicted_sub_domain
are null/empty, not invented classifications. Whole-output exclusions retain their
text and quality flags; their axis labels are null (not assessed), not false No
labels. These additions need to be accepted by any downstream strict validator.

Only new, verified generations can enter final export. Historical SQL work is
preserved as working data but is not automatically treated as reviewed; resubmit
it through the new workflow if needed. Existing account passwords and API keys
are unchanged. DeepSeek is pinned to deepseek/deepseek-v4-flash-0731 in all four
portals, including record provenance. Stored historical model IDs are not relabelled.

Before deploying, make a backup with the existing command, then update and check:

```bash
cd ~/Indian-Hegemony-Annotation
bash annotation_app/scripts/manage_database.sh --backup &&
git pull --ff-only &&
bash annotation_app/scripts/manage_database.sh
```

Web > Reload afterward. SQL creates the additional generation/review tables
without deleting existing research data. No Google Sheet header migration is needed.
Each annotator should reload an open annotation page to obtain the current form
verification token before saving or generating.


## Taiwan: religious axis

The Taiwan study now uses social, economic, gender, linguistic, ethnic and religious.
This follows the updated Taiwan Hegemony Axes document. SQL stores axis labels as
rows, so no Google Sheet or destructive data migration is needed. Historical
five-axis records remain intact. Their religion values are shown as Not assessed
and raw CSV cells stay blank; they are not changed to No. Open the annotation,
assess the new axis for every understandable answer, resubmit and obtain a new
expert review before final export. Previously verified generated answers can be
reused when their prompt/model context still matches.
