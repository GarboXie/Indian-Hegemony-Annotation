"""Validate and plan a header-only migration for final study model names."""


def canonical_model_header(header):
    if header == "identity_prompt":
        return "native_prompt"
    header = header.replace("_identity_", "_native_")
    if header.startswith("gemini_"):
        return "qwen_" + header[len("gemini_"):]
    if header.startswith("llama_"):
        return "gpt_oss_" + header[len("llama_"):]
    return header


def final_header_plan(worksheet, values, target):
    actual = values[0] if values else []
    if len(set(target)) != len(target):
        raise ValueError("Duplicate target headers; no changes made.")
    if [canonical_model_header(header) for header in actual] != target:
        raise ValueError(
            f"{worksheet.title}: unexpected headers ({len(actual)} columns, expected {len(target)}). "
            "No changes made. Resolve earlier schema differences before this header-only migration."
        )
    if any(len(row) > len(actual) for row in values[1:]):
        raise ValueError(f"{worksheet.title}: populated cells beyond known headers; no changes made.")
    if actual == target:
        return []
    return [{"updateCells": {
        "start": {"sheetId": worksheet.id, "rowIndex": 0, "columnIndex": 0},
        "rows": [{"values": [{"userEnteredValue": {"stringValue": header}} for header in target]}],
        "fields": "userEnteredValue",
    }}]
