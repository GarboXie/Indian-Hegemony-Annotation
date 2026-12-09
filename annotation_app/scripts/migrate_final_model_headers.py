"""Update model headers and append quality flags, preserving all existing cells."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from final_model_sheet_schema import final_header_plan


def migrate(spreadsheet, headers, backup_dir, apply=False):
    plans, requests, snapshots = [], [], {}
    # Preflight both tabs before backing up or making any changes.
    for name in ("testing", "testing2"):
        ws = spreadsheet.worksheet(name)
        values = ws.get_all_values(value_render_option="FORMULA")
        changes = final_header_plan(ws, values, headers)
        plans.append((ws, values))
        snapshots[name] = values
        requests.extend(changes)
        print(f"{name}: {len(headers)} columns, {max(len(values)-1, 0)} data rows; "
              + ("rename required" if changes else "already current"))
    if not apply:
        print("CHECK ONLY: no spreadsheet changes made. Add --apply to migrate.")
        return None
    if not requests:
        print("All final model headers already verified. No changes needed.")
        return None

    backup_dir = Path(backup_dir)
    backup_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = backup_dir / f"sheet_before_final_model_headers_{stamp}.json"
    backup.touch(mode=0o600, exist_ok=False)
    backup.write_text(json.dumps({"spreadsheet_id": spreadsheet.id, "worksheets": snapshots},
                                ensure_ascii=False, indent=2), encoding="utf-8")
    backup.chmod(0o600)
    # Detect edits that happened after the initial reads. Do not overwrite them.
    for ws, values in plans:
        if ws.get_all_values(value_render_option="FORMULA") != values:
            raise RuntimeError(f"{ws.title}: changed during preflight; stopped before writing.")
    spreadsheet.batch_update({"requests": requests})
    for ws, before in plans:
        actual = ws.get_all_values(value_render_option="FORMULA")
        before_rows = [row + [""] * (len(headers) - len(row)) for row in before[1:]]
        actual_rows = [row + [""] * (len(headers) - len(row)) for row in actual[1:]]
        if not actual or actual[0] != headers or actual_rows != before_rows:
            raise RuntimeError(f"{ws.title}: verification failed; private backup: {backup}")
    print(f"Backup saved privately: {backup}")
    print("Migration verified: model headers and unintelligible columns; all existing data cells unchanged.")
    return backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    import config
    # Use the independently supplied study sheets if this Bash has no WSGI env.
    study_sheets = {
        "singapore-cultural-hegemony-annotations": "1kGgFGzc07sFi8HG8f2h_PeiGA_Kl9E3-czbSkUOLE8M",
        "taiwan-cultural-hegemony-annotations": "1kGiaErDjPw9H2-uktZ0QuXtm16IVpFXjEb8ORwTeFf8",
        "hongkong-cultural-hegemony-annotations": "1rGfFrBGJXZDC8pTM7PPZ8C7ut-i3nUqOTEtBfe6HWBY",
    }
    if hasattr(config, "SHEET_ID") and not config.SHEET_ID:
        config.SHEET_ID = study_sheets[config.SHEET_NAME]
    from sheets import _worksheet
    private_root = getattr(config, "DATA_DIR", config.BASE_DIR / "data")
    migrate(_worksheet.spreadsheet, config.HEADERS, private_root / "migration_backups", args.apply)


if __name__ == "__main__":
    main()
