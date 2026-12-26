"""Initialize/check a private database, or make a consistent backup. No legacy imports."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from config import DATABASE_PATH, STUDY_ID, SQL_DATA_DIR
from sql_store import initialize_database, backup_database, connect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup',action='store_true')
    args = parser.parse_args()
    if initialize_database() != 'ok':
        raise RuntimeError('Database integrity check failed.')
    with connect() as conn:
        count = conn.execute('SELECT COUNT(*) FROM annotations').fetchone()[0]
    print(f'{STUDY_ID}: SQL database ready; {count} annotations; integrity verified.')
    print(f'Private database: {DATABASE_PATH}')
    print('Google Sheets and legacy annotation files are not read or imported.')
    if args.backup:
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        target = SQL_DATA_DIR/'backups'/f'portal_{stamp}.sqlite3'
        backup_database(target)
        print(f'Verified private backup: {target}')


if __name__ == '__main__':
    main()
