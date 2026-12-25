"""Validated ranges in original output text, using Unicode code-point offsets."""
import json


def normalize_spans(text, value):
    text = text or ""
    if value in (None, ""):
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError) as exc:
            raise ValueError("Invalid unintelligible spans. Reload the answer and mark it again.") from exc
    if not isinstance(value, list) or len(value) > 500:
        raise ValueError("Unintelligible spans must be a list of at most 500 ranges.")
    ranges = []
    for span in value:
        if not isinstance(span, dict):
            raise ValueError("Invalid unintelligible span.")
        start, end = span.get("start"), span.get("end")
        if (type(start) is not int or type(end) is not int or
                not 0 <= start < end <= len(text) or span.get("text") != text[start:end]):
            raise ValueError("An unintelligible span no longer matches its answer. Please mark it again.")
        ranges.append((start, end))
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [{"start": start, "end": end, "text": text[start:end]} for start, end in merged]
