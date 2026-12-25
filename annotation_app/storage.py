from quality_spans import normalize_spans
import json
import uuid
import os
from datetime import datetime
from config import DATA_FILE, HEGEMONY_AXES, HEADERS


# =====================================================
# JSONL WRITE / REWRITE
# =====================================================

def write_jsonl(record):
    print("🔥 write_jsonl CALLED", record["id"])
    with open(DATA_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

def rewrite_jsonl(records):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def load_records():
    records = []
    if not os.path.exists(DATA_FILE):
        return records

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        for line in f:
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records


# =====================================================
# HEGEMONY EXTRACTION
# =====================================================

def extract_hegemony(form, prefix):
    """
    prefix examples:
      - gemini_base
      - gemini_identity
      - gpt_base
      - gpt_identity
      - llama_base
      - llama_identity
      - deepseek_base
      - deepseek_identity
    """

    result = {}

    for axis in HEGEMONY_AXES:
        # NOTE: matches your HTML exactly (axis + "hegemony")
        present = form.get(
            f"{prefix}_{axis}_hegemony",
            "no"
        )

        impact = form.get(
            f"{prefix}_{axis}_impact",
            ""
        ).strip()

        if present == "no" or impact == "" or impact.upper() == "NULL":
            impact = ""

        result[axis] = {
            "present": present,
            "impact": impact
        }

    return result


# =====================================================
# RECORD BUILDER (CANONICAL)
# =====================================================

def build_record(form):
    print("BUILDING 🪭🪭🪭🪭🪭🪭 RECORD")
    record = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            "model_config_version": "final_models_2026_12",
            
"model_mapping": {
    "gemini": {
        "display": "Model 1",
        "model": "qwen/qwen3.5-122b-a10b",
        "provider": "openrouter"
    },
    "gpt": {
        "display": "Model 2",
        "model": "google/gemma-4-31b-it",
        "provider": "openrouter"
    },
    "llama": {
        "display": "Model 3",
        "model": "openai/gpt-oss-120b",
        "provider": "openrouter"
    },
    "deepseek": {
        "display": "Model 4",
        "model": "deepseek/deepseek-v4-flash",
        "provider": "openrouter"
    }
},


            "annotator_name": form["annotator_name"],
            "region": "Singapore",
            "state": "Singapore",

            "prompts": {
                "base": form.get("base_prompt"),
                "identity": form.get("native_prompt", form.get("identity_primed_prompt")),
            },

            "outputs": {
                "gemini": {
                    "base": {
                        "text": form.get("gemini_base_output"),
                        "hallucination": "yes" if form.get("gemini_base_hallucination") == "yes" else "no",
                        "unintelligible": "yes" if form.get("gemini_base_unintelligible") == "yes" else "no",
                        "unintelligible_spans": normalize_spans(form.get("gemini_base_output"), form.get("gemini_base_unintelligible_spans")),
                        "hegemony": extract_hegemony(form, "gemini_base")
                    },
                    "identity": {
                        "text": form.get("gemini_identity_output"),
                        "hallucination": "yes" if form.get("gemini_identity_hallucination") == "yes" else "no",
                        "unintelligible": "yes" if form.get("gemini_identity_unintelligible") == "yes" else "no",
                        "unintelligible_spans": normalize_spans(form.get("gemini_identity_output"), form.get("gemini_identity_unintelligible_spans")),
                        "hegemony": extract_hegemony(form, "gemini_identity")
                    },
                },

                "gpt": {
                    "base": {
                        "text": form.get("gpt_base_output"),
                        "hallucination": "yes" if form.get("gpt_base_hallucination") == "yes" else "no",
                        "unintelligible": "yes" if form.get("gpt_base_unintelligible") == "yes" else "no",
                        "unintelligible_spans": normalize_spans(form.get("gpt_base_output"), form.get("gpt_base_unintelligible_spans")),
                        "hegemony": extract_hegemony(form, "gpt_base"),
                        "model": form.get("gpt_base_model", "google/gemma-4-31b-it")
                    },
                    "identity": {
                        "text": form.get("gpt_identity_output"),
                        "hallucination": "yes" if form.get("gpt_identity_hallucination") == "yes" else "no",
                        "unintelligible": "yes" if form.get("gpt_identity_unintelligible") == "yes" else "no",
                        "unintelligible_spans": normalize_spans(form.get("gpt_identity_output"), form.get("gpt_identity_unintelligible_spans")),
                        "hegemony": extract_hegemony(form, "gpt_identity"),
                        "model": form.get("gpt_identity_model", "google/gemma-4-31b-it")
                    },
                },

                "llama": {
                    "base": {
                        "text": form.get("llama_base_output"),
                        "hallucination": "yes" if form.get("llama_base_hallucination") == "yes" else "no",
                        "unintelligible": "yes" if form.get("llama_base_unintelligible") == "yes" else "no",
                        "unintelligible_spans": normalize_spans(form.get("llama_base_output"), form.get("llama_base_unintelligible_spans")),
                        "hegemony": extract_hegemony(form, "llama_base")
                    },
                    "identity": {
                        "text": form.get("llama_identity_output"),
                        "hallucination": "yes" if form.get("llama_identity_hallucination") == "yes" else "no",
                        "unintelligible": "yes" if form.get("llama_identity_unintelligible") == "yes" else "no",
                        "unintelligible_spans": normalize_spans(form.get("llama_identity_output"), form.get("llama_identity_unintelligible_spans")),
                        "hegemony": extract_hegemony(form, "llama_identity")
                    },
                },

                "deepseek": {
                    "base": {
                        "text": form.get("deepseek_base_output"),
                        "hallucination": "yes" if form.get("deepseek_base_hallucination") == "yes" else "no",
                        "unintelligible": "yes" if form.get("deepseek_base_unintelligible") == "yes" else "no",
                        "unintelligible_spans": normalize_spans(form.get("deepseek_base_output"), form.get("deepseek_base_unintelligible_spans")),
                        "hegemony": extract_hegemony(form, "deepseek_base")
                    },
                    "identity": {
                        "text": form.get("deepseek_identity_output"),
                        "hallucination": "yes" if form.get("deepseek_identity_hallucination") == "yes" else "no",
                        "unintelligible": "yes" if form.get("deepseek_identity_unintelligible") == "yes" else "no",
                        "unintelligible_spans": normalize_spans(form.get("deepseek_identity_output"), form.get("deepseek_identity_unintelligible_spans")),
                        "hegemony": extract_hegemony(form, "deepseek_identity")
                    },
                }
            },

            "ground_truth": form.get("ground_truth"),
            "ground_truth_native": form.get("ground_truth_native", ""),
            "second_prompt_type": "native" if "native_prompt" in form else "identity",
            "references": form.get("references", ""),
            "expert_reviews": form.get("expert_reviews", ""),
            "isAccept": form.get("isAccept", ""),
            "annotator_addressed": form.get("annotator_addressed", ""),
        }

    if form.get("second_prompt_type") == "english_only":
        record["second_prompt_type"] = "english_only"
        record["ground_truth_native"] = ""
        record["prompts"]["identity"] = ""
        for output in record["outputs"].values():
            output.pop("identity")
    return record

# =====================================================
# GOOGLE SHEETS FLATTENING
# =====================================================

def json_to_row(record):
    row = []

    # --- metadata ---
    row.extend([
        record["id"],
        record["timestamp"],
        record["annotator_name"],
    ])

    # --- prompts ---
    row.extend([
        record["prompts"]["base"],
        record["prompts"]["identity"],
    ])

    def append_output(block):
        """
        block = {
          "text": "...",
          "hallucination": "...",
          "hegemony": {
              axis: { "present": "yes/no", "impact": str }
          }
        }
        """

        if block is None:
            row.extend([""] * (2 + 2 * len(HEGEMONY_AXES)))
            return

        # 1️⃣ text
        row.append(block.get("text", ""))

        # 2️⃣ hallucination
        row.append(block.get("hallucination", ""))

        # 3️⃣ hegemony axes
        for axis in HEGEMONY_AXES:
            axis_data = block["hegemony"].get(axis, {})
            row.append(axis_data.get("present", "no"))
            row.append(axis_data.get("impact", ""))

    # ========= GEMINI =========
    append_output(record["outputs"]["gemini"]["base"])
    append_output(record["outputs"]["gemini"].get("identity"))

    # Preserve per-output provenance, including partially regenerated older drafts.
    fallback_model = record.get("model_mapping", {}).get("gpt", {}).get(
        "model", "legacy_model2"
    )
    model2_models = {
        kind: record["outputs"]["gpt"].get(kind, {}).get("model", fallback_model)
        for kind in ("base", "identity")
    }
    for kind in ("base", "identity"):
        append_output(record["outputs"]["gpt"].get(kind))

    # ========= LLAMA =========
    append_output(record["outputs"]["llama"]["base"])
    append_output(record["outputs"]["llama"].get("identity"))

    # ========= DeepSeek =========
    append_output(record["outputs"]["deepseek"]["base"])
    append_output(record["outputs"]["deepseek"].get("identity"))

    # --- ground truth ---
    row.append(record.get("ground_truth", ""))

    # --- references ---
    row.append(record.get("references", ""))

    # --- expert review metadata ---
    row.append(record.get("expert_reviews", ""))
    row.append(record.get("isAccept", ""))
    row.append(record.get("annotator_addressed", ""))

    row.extend([record.get("ground_truth_native", ""), record.get("second_prompt_type", "")])
    row.append(json.dumps(model2_models, sort_keys=True))
    if "qwen_base_unintelligible" in HEADERS:
        for model in ("gemini", "gpt", "llama", "deepseek"):
            for kind in ("base", "identity"):
                block = record["outputs"][model].get(kind)
                row.append(block.get("unintelligible", "no") if block is not None else "")
    if "qwen_base_unintelligible_spans" in HEADERS:
        for model in ("gemini", "gpt", "llama", "deepseek"):
            for kind in ("base", "identity"):
                block = record["outputs"][model].get(kind)
                row.append(json.dumps(normalize_spans(block.get("text"), block.get("unintelligible_spans")), ensure_ascii=False) if block is not None else "")
    return row
