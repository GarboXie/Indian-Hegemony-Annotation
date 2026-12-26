> **Current storage: SQLite.** See [SQL_STORAGE.md](SQL_STORAGE.md) for setup and backups.
> The older Google Sheets setup/migration instructions below are historical; do not run them for new collection.

# Singapore portal deployment

Deploy the `singapore-zone-portal` branch in a separate checkout and web application.
Do not reload or repoint the Mainland China application. Never copy Pilot annotations,
registered accounts, review assignments, databases or drafts into this deployment.

## English and Singlish annotation

New annotations include an English base prompt and ground truth, plus a Singlish
native prompt and ground truth. All four models generate both outputs. Native
requests use `Answer in no more than 150 words in Singlish.`; base requests retain
the English system prompt. Existing English-only records and drafts remain in
their original single-prompt format when loaded or reviewed. Use Fresh Annotate
to start a new bilingual annotation. Existing native spreadsheet columns are
reused, so this update needs no worksheet migration.

## Persistent storage

Set `SINGAPORE_DATA_ROOT` to a dedicated persistent directory. All runtime data is
stored under its `singapore/` child: annotations.jsonl, annotators.json, drafts/,
notes/, iaa_reviews.db, prompt_embeddings.json and review assignments. The default
is annotation_app/data/singapore/. Keep it outside the public static directory.
The cookie name is singapore_portal_session; use a new session signing key.

## Private settings

Configure these in the server environment (never commit actual values):

- SINGAPORE_FLASK_SECRET_KEY (new random value)
- SINGAPORE_ANNOTATOR_PASSWORD_HASH (new signup code hash)
- SINGAPORE_ADMIN_USERNAME
- SINGAPORE_ADMIN_PASSWORD_HASH (new admin password hash)
- SINGAPORE_GROQ_QWEN_API_KEY
- SINGAPORE_GROQ_GPT_OSS_API_KEY
- SINGAPORE_OPENROUTER_LLAMA_API_KEY
- SINGAPORE_OPENROUTER_DEEPSEEK_API_KEY
- SINGAPORE_OPENROUTER_EMBEDDING_API_KEY (optional dedicated embeddings key)
- SINGAPORE_GOOGLE_CREDS_PATH (private service-account file)
- SINGAPORE_SHEET_ID (new dedicated spreadsheet ID)

User-supplied candidate Singapore Sheet ID:
`1kGgFGzc07sFi8HG8f2h_PeiGA_Kl9E3-czbSkUOLE8M`.
Its title, worksheets and service-account permissions still require verification.

Alternatively, application keys may be stored in the ignored private file
annotation_app/accounts/singapore/apikeys.json using the original unprefixed key
names. Environment settings override the file. No legacy accounts/apikeys.json
or legacy Google credentials are loaded.

Create a new spreadsheet titled `singapore-cultural-hegemony-annotations`, with
worksheets `testing`, `testing2` and `testreview`. Share only this new spreadsheet
with the Singapore service account as editor. The app opens by ID and validates
the title before writing. Never supply the Mainland China or Pilot sheet ID.

## Launch

Install annotation_app/requirements.txt in a separate virtual environment.
Point the new web application's WSGI configuration to annotation_app/wsgi.py
and its virtual environment to that environment. Supply private settings before
importing the WSGI application. Leave LOCAL_DEMO unset in production.

For PythonAnywhere, use a separate Web app/domain and checkout directory; do not
edit the existing Mainland app's WSGI configuration. Account, domain, persistent
directory and new Sheet ID must be chosen before final deployment.

## Verification

Run `python -B tests/test_singapore.py` locally. It uses a temporary isolated
directory, generated test credentials and mocked model responses, without external
API requests or reading private credentials. It does not verify live provider
access or Google Sheets permissions. After deployment, verify those separately
and then exercise signup, eight Base/Identity outputs, draft saving, confirmation,
admin review and CSV export in the new portal.

Peer-review assignment lists start empty until Singapore annotators are onboarded.

## Check Similarity

Semantic prompt checking uses the existing OpenRouter embedding model
sentence-transformers/all-minilm-l6-v2. It searches only the Singapore index,
without state/subzone selection, over saved Base prompts. It excludes the current
annotation when editing. The unchanged score threshold is 0.65 (near duplicate:
0.90), minimum input length is 40 characters, and up to five matches are shown.

Embedding credentials are selected in this order: OPENROUTER_EMBEDDING_API_KEY,
legacy OPENAI_API_KEY (historically an OpenRouter key), OPENROUTER_LLAMA_API_KEY,
OPENROUTER_DEEPSEEK_API_KEY. Thus the four-model setup needs no extra key unless
its OpenRouter keys are restricted from using the embedding model. Embedding
requests use provider credits according to the provider's pricing. No algorithm
fallback or additional chat-generation model is used.

Saving creates/updates the embedding; unchanged prompts reuse the saved vector.
An empty index is reported explicitly rather than shown as a successful no-match
check. Rebuild missing or outdated embeddings for existing records from the
Singapore primary sheet in the configured virtual environment:

```bash
python annotation_app/scripts/backfill_prompt_embeddings.py
```

This reads the sheet and writes only the private Singapore similarity index;
it calls OpenRouter for missing or changed embeddings and leaves annotation rows
unchanged. Errors exit nonzero and do not expose credentials or response bodies.
Run tests/test_prompt_similarity.py and tests/test_singapore.py for mocked checks.

## Model column names

Singapore Sheets and CSV exports use actual model-name prefixes. The annotation
webpage retains its blinded Model 1–4 display.

| Sheet prefix | Internal alias | Backend model |
| --- | --- | --- |
| qwen | gemini | qwen/qwen3.8-27b (Groq) |
| gpt_oss | gpt | openai/gpt-oss-120b (Groq) |
| llama | llama | meta-llama/llama-4-maverick (OpenRouter) |
| deepseek | deepseek | deepseek/deepseek-v3.2 (OpenRouter) |

Legacy aliases remain in form fields, generation routes, saved drafts and JSON
records. They do not identify the actual provider model. Sheets and CSV exports
omit region and state: testing/testing2 now have 122 columns, testreview has 15.
Internally Singapore is a fixed study location so existing draft and review logic
remains compatible. Readers accept legacy, neutral and actual model prefixes.
Old worksheet schemas require explicit migration; the app refuses to overwrite
their headers. Run
`python -B tests/test_sheet_columns.py` to check migration and reading compatibility.

### Migrate existing worksheets

Pause annotation activity for the update. Download the new branch code in the
Singapore checkout, then in its virtual environment set SINGAPORE_SHEET_ID and run:

```bash
python annotation_app/scripts/migrate_singapore_sheet.py
```

This first command is read only and validates all three schemas. Then apply:

```bash
python annotation_app/scripts/migrate_singapore_sheet.py --apply
```

The migration saves a private snapshot under data/singapore/migration_backups/,
deletes region/state columns and renames model headers in one atomic Sheets batch,
and reads back all sheets to verify headers and every retained cell. Both previous
124-column annotation schemas are accepted. Already migrated sheets are skipped.
Reload the Singapore Web app immediately afterward before resuming annotation.
Do not reload the old app against the new schema, manually rename headers, reorder
columns or delete data rows. If verification fails, retain the snapshot and stop
annotation activity for investigation; do not re-run old code against the new sheet.

## Free hosting choice (checked 2026-10-24)

A separate PythonAnywhere free account is a candidate for this app: each free
account has one web app, a single worker and a monthly renewal requirement.
The published allowlist currently includes api.groq.com and openrouter.ai.
Validate real API calls from the chosen account before launch. Official sources:
https://help.pythonanywhere.com/pages/FreeAccountsFeatures/
https://www.pythonanywhere.com/whitelist/

Render Free is not a direct fit for the current local-file storage: idle sleep,
restart and redeploy discard local accounts, drafts and SQLite reviews. Using it
would require an external persistent datastore for all of those, not only Sheets.
https://render.com/docs/free
