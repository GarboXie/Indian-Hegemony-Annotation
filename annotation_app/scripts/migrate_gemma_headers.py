"""Apply and verify the Gemma-only Model 2 schema on both annotation tabs."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    from config import GEMMA_ONLY_HEADERS as HEADERS, PRE_GEMMA_HEADERS, EXPANDED_GEMMA_HEADERS
    from sheets import MAIN_SHEET, BACKUP_SHEET, _worksheet
    from model2_sheet_schema import migration_plan

    spreadsheet = _worksheet.spreadsheet
    plans, requests = [], []
    for name in (MAIN_SHEET, BACKUP_SHEET):
        worksheet = spreadsheet.worksheet(name)
        values = worksheet.get_all_values(value_render_option="FORMULA")
        changes, expected = migration_plan(
            worksheet, values, PRE_GEMMA_HEADERS, EXPANDED_GEMMA_HEADERS, HEADERS
        )
        plans.append((worksheet, expected))
        requests.extend(changes)
    if requests:
        spreadsheet.batch_update({"requests": requests})
    for worksheet, expected in plans:
        actual = worksheet.get_all_values(value_render_option="FORMULA")
        if not actual or actual[0] != HEADERS:
            raise RuntimeError(f"{worksheet.title}: header verification failed.")
        rows = [row + [""] * (len(HEADERS) - len(row)) for row in actual[1:]]
        if rows != expected:
            raise RuntimeError(f"{worksheet.title}: data verification failed.")
        print(f"{worksheet.title}: Gemma headers verified; {len(HEADERS)} columns, {len(rows)} data rows.")


if __name__ == "__main__":
    main()
