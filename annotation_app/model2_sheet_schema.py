"""Plan a Model 2 header migration while leaving unrelated cells in place."""
import json


def normalized_header(header):
    if header == "identity_prompt":
        return "native_prompt"
    return header.replace("_identity_", "_native_")


def migration_plan(worksheet, values, previous, expanded, target):
    actual = values[0] if values else []
    normalized = [normalized_header(header) for header in actual]
    if normalized not in (previous, previous[:-2], expanded, target):
        raise ValueError(f"{worksheet.title}: unexpected headers.")
    if any(len(row) > len(actual) for row in values):
        raise ValueError(f"{worksheet.title}: populated cells beyond the known headers.")
    if actual == target:
        return [], [row + [""] * (len(target) - len(row)) for row in values[1:]]

    requests, expected = [], []
    if worksheet.col_count < len(target):
        requests.append({"appendDimension": {
            "sheetId": worksheet.id, "dimension": "COLUMNS",
            "length": len(target) - worksheet.col_count,
        }})
    for row_number, row in enumerate(values[1:], start=1):
        padded = row + [""] * (len(actual) - len(row))
        row_map = dict(zip(normalized, padded))
        transformed = [row_map.get(header, "") for header in target]
        for kind in ("base", "native"):
            new_output = f"gemma_{kind}_output"
            target_start = target.index(new_output)
            legacy_start = previous[target_start]
            old_start = normalized.index(
                legacy_start if legacy_start in normalized else new_output
            )
            end = target_start + 2
            while end < len(target) and target[end].startswith(f"gemma_{kind}_"):
                end += 1
            width = end - target_start
            use_new = False
            if normalized == expanded:
                raw_model = row_map.get("model2_model", "")
                models = json.loads(raw_model) if raw_model.startswith("{") else {}
                model_kind = "identity" if kind == "native" else kind
                use_new = (
                    models.get(model_kind, raw_model) == "google/gemma-4-31b-it"
                    or (not raw_model and bool(row_map.get(new_output, "").strip()))
                )
            source_start = normalized.index(new_output) if use_new else old_start
            transformed[target_start:end] = padded[source_start:source_start + width]
            if use_new:
                requests.append({"copyPaste": {
                    "source": {
                        "sheetId": worksheet.id, "startRowIndex": row_number,
                        "endRowIndex": row_number + 1, "startColumnIndex": source_start,
                        "endColumnIndex": source_start + width,
                    },
                    "destination": {
                        "sheetId": worksheet.id, "startRowIndex": row_number,
                        "endRowIndex": row_number + 1, "startColumnIndex": target_start,
                        "endColumnIndex": end,
                    },
                    "pasteType": "PASTE_NORMAL",
                }})
        expected.append(transformed)

    requests.append({"updateCells": {
        "start": {"sheetId": worksheet.id, "rowIndex": 0, "columnIndex": 0},
        "rows": [{"values": [{"userEnteredValue": {"stringValue": header}} for header in target]}],
        "fields": "userEnteredValue",
    }})
    if normalized == expanded:
        requests.append({"deleteDimension": {"range": {
            "sheetId": worksheet.id, "dimension": "COLUMNS",
            "startIndex": len(target), "endIndex": len(expanded),
        }}})
    return requests, expected
