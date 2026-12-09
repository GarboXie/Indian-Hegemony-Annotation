#!/usr/bin/env bash
set -euo pipefail
repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
branch="$(git -C "$repo_root" branch --show-current)"
case "$branch" in
  chinese-zone-portal) portal_python="$repo_root/.venv/bin/python" ;;
  singapore-zone-portal) portal_python="$HOME/.virtualenvs/singapore-portal/bin/python" ;;
  taiwan-zone-portal) portal_python="$HOME/.virtualenvs/taiwan-portal/bin/python" ;;
  hongkong-zone-portal) portal_python="$HOME/.virtualenvs/hongkong-portal/bin/python" ;;
  *) echo "Unrecognized portal branch; stopped without changes." >&2; exit 1 ;;
esac
if [ ! -x "$portal_python" ]; then
  echo "Portal virtualenv Python not found: $portal_python" >&2
  exit 1
fi
exec "$portal_python" "$repo_root/annotation_app/scripts/migrate_final_model_headers.py" --apply
