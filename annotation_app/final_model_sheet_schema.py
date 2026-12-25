"""Plan header renames and appended quality flags without moving existing data."""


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
    normalized = [canonical_model_header(header) for header in actual]
    flags = [f"{model}_{kind}_unintelligible" for model in ("qwen", "gemma", "gpt_oss", "deepseek")
             for kind in ("base", "native")]
    span_headers = [header + "_spans" for header in flags]
    allowed = [target]
    if target[-8:] == span_headers:
        allowed.append(target[:-8])
        if target[-16:-8] == flags:
            allowed.append(target[:-16])
    elif target[-8:] == flags:
        allowed.append(target[:-8])
    if len(set(target)) != len(target):
        raise ValueError("Duplicate target headers; no changes made.")
    if normalized not in allowed:
        raise ValueError(f"{worksheet.title}: unexpected headers ({len(actual)} columns, expected {len(target)}). "
                         "No changes made. Resolve earlier schema differences before this migration.")
    if any(len(row) > len(actual) for row in values[1:]):
        raise ValueError(f"{worksheet.title}: populated cells beyond known headers; no changes made.")
    if actual == target:
        return []
    requests = []
    count = getattr(worksheet, "col_count", len(actual))
    if count < len(target):
        requests.append({"appendDimension": {"sheetId": worksheet.id, "dimension": "COLUMNS",
                                              "length": len(target) - count}})
    requests.append({"updateCells": {
        "start": {"sheetId": worksheet.id, "rowIndex": 0, "columnIndex": 0},
        "rows": [{"values": [{"userEnteredValue": {"stringValue": header}} for header in target]}],
        "fields": "userEnteredValue",
    }})
    return requests
