"""Privately configure the OpenRouter key used by Model 2 (Gemma)."""
from getpass import getpass
import json
import os
from pathlib import Path
import subprocess
import tempfile

import requests


def main():
    root = Path(__file__).resolve().parents[2]
    branch = subprocess.check_output(
        ["git", "branch", "--show-current"], cwd=root, text=True
    ).strip()
    folders = {
        "chinese-zone-portal": "", "singapore-zone-portal": "singapore",
        "taiwan-zone-portal": "taiwan", "hongkong-zone-portal": "hongkong",
    }
    if branch not in folders:
        raise SystemExit("Unrecognized portal branch.")
    path = root / "annotation_app/accounts" / folders[branch] / "apikeys.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    print("Portal", branch)
    key = getpass("Model 2 Gemma OpenRouter API Key: ").strip()
    if not key or key != getpass("Confirm API Key: ").strip():
        raise SystemExit("Empty or mismatching keys. Configuration not changed.")
    response = requests.get(
        "https://openrouter.ai/api/v1/key",
        headers={"Authorization": f"Bearer {key}"},
        timeout=20, allow_redirects=False,
    )
    if response.status_code != 200:
        raise SystemExit(f"Key validation returned HTTP {response.status_code}. Configuration not changed.")
    config["OPENROUTER_GEMMA_API_KEY"] = key
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as handle:
        json.dump(config, handle, indent=2)
        handle.write("\n")
    os.replace(handle.name, path)
    print("Model 2 key saved. Reload the web app to apply it.")


if __name__ == "__main__":
    main()
