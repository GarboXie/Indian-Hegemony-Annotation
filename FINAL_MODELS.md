> **Current storage: SQLite.** See [SQL_STORAGE.md](SQL_STORAGE.md) for setup and backups.
> The older Google Sheets setup/migration instructions below are historical; do not run them for new collection.

# Final study model configuration

All four portals use the same model order and OpenRouter endpoint:

| Blind label | Model ID | Credential lookup |
| --- | --- | --- |
| Model 1 | `qwen/qwen3.5-122b-a10b` | `OPENROUTER_QWEN_API_KEY`, otherwise existing `OPENROUTER_GEMMA_API_KEY` |
| Model 2 | `google/gemma-4-31b-it` | existing `OPENROUTER_GEMMA_API_KEY` |
| Model 3 | `openai/gpt-oss-120b` | `OPENROUTER_GPT_OSS_API_KEY`, otherwise existing `OPENROUTER_LLAMA_API_KEY` |
| Model 4 | `deepseek/deepseek-v4-flash-0731` | existing `OPENROUTER_DEEPSEEK_API_KEY` |

Qwen no longer uses Groq. Never put a Groq key into an OpenRouter setting.
Credential reuse does not guarantee available credits or permission to invoke
every model. A provider error never switches to a different study model.
Dedicated keys are optional in the portal's ignored private apikeys.json file.
The Singapore, Taiwan and Hong Kong branches also accept their usual regional
environment prefixes followed by the new setting names. Never commit or print keys.

Base answers remain English. Native answers retain each portal's configured
language, including Singlish for Singapore. Every model receives the existing
150-word instruction and reasoning enabled. Only final answer content reaches
the annotator. Temperature and hard token limits remain unspecified.

Internal route/form identifiers remain compatible: `gemini` means Model 1,
`gpt` means Model 2, `llama` means Model 3, and `deepseek` means Model 4.
Public output column prefixes are `qwen`, `gemma`, `gpt_oss`, and `deepseek`.
Model 3's internal `llama` slot maps to public `gpt_oss` columns. Existing sheets
must run the explicit backed-up header migration below before reloading the app.
The migration updates headers, appends eight unintelligible columns, and verifies all existing data cells unchanged.
Historical answers retain their original content: a final-model column label
does not retroactively establish the actual model version of an older answer.
Start a fresh annotation after deploying the final models.

## Deploy

In each portal's own PythonAnywhere Bash console, run:

```bash
cd ~/Indian-Hegemony-Annotation
git pull --ff-only
bash annotation_app/scripts/migrate_final_model_headers.sh
```

Reload that portal's web app and choose Fresh Annotate. The same command updates testing and testing2 after preflight and a private backup.
It leaves testreview unchanged because that tab has no model-specific columns. Test both Base and Native generation with all four blind model buttons.
Automated checks mock provider requests and do not spend API credits. Live model
availability, account restrictions and balances require a server-side generation test.

## Provider references (verified December 9, 2026)

- https://openrouter.ai/qwen/qwen3.5-122b-a10b
- https://openrouter.ai/google/gemma-4-31b-it
- https://openrouter.ai/openai/gpt-oss-120b
- https://openrouter.ai/deepseek/deepseek-v4-flash


## Unintelligible answers

Every Base and Native output has an independent Unintelligible checkbox. It does
not delete the original answer or replace hallucination/axis labels. Saving drafts,
submitting, reloading, expert review, peer review, examples and CSV export retain
the flag. Generating a replacement answer clears that answer's checkbox only after
a successful response. Existing annotations without a flag remain unmarked.

The worksheet appends eight yes/no columns, such as qwen_base_unintelligible and
gpt_oss_native_unintelligible. Existing cells retain their positions. English-only
Singapore records leave the unused Native flag cells blank. Run the migration
wrapper above before reloading. Blank flag cells on historical sheet rows mean
unmarked, not a retrospective assessment of their intelligibility.


## Partially unintelligible passages

Each Base and Native output supports Mark passages. In this mode the original
text is displayed without Markdown formatting so selection offsets stay exact.
Select text, click Mark as unintelligible, and remove individual marks if needed.
Whole-output Unintelligible remains independent. Mark the rest of the answer as usual.

Eight appended `*_unintelligible_spans` columns store JSON arrays of
`{start, end, text}`. Offsets are zero-based Unicode code points, end exclusive,
against the unchanged original output. Overlapping/adjacent ranges merge.
Old records default to no spans. Whole-output flags override partial coverage
when computing excluded content; percentages shown here count characters,
not completed annotations. Regenerating successfully clears that answer's marks;
failed generation preserves its answer and marks.

Run `bash annotation_app/scripts/migrate_final_model_headers.sh` again in each
PythonAnywhere account before Web > Reload. Migration backs up both annotation
tabs and appends columns without changing existing data. Review tab is unchanged.
