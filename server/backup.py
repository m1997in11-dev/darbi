"""Local-development SQLite snapshot and restore; contains private data. Never upload."""
import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path

REQUIRED = {'accounts','drivers','vehicles','trips','bookings','sessions','otp','trip_tracking'}

def validate(db):
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not REQUIRED <= tables:
        raise ValueError('Not a Darbi database')
    if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
        raise ValueError('Database integrity check failed')
    if db.execute('PRAGMA foreign_key_check').fetchone() is not None:
        raise ValueError('Database has invalid relationships')

def snapshot(source, destination, *, restore=False):
    source, destination = Path(source), Path(destination)
    if not source.is_file():
        raise FileNotFoundError(source)
    if source.resolve() == destination.resolve():
        raise ValueError('Source and destination must differ')
    # Exclusive create: never overwrite an existing database or follow a target symlink.
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(fd)
    try:
        with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True,timeout=10)) as src, closing(sqlite3.connect(destination,timeout=10)) as dst:
            src.backup(dst)
            validate(dst)
            if restore:
                with dst:
                    dst.execute('DELETE FROM trip_tracking')
                    dst.execute('DELETE FROM sessions')
                    dst.execute('DELETE FROM otp')
                    dst.execute('UPDATE drivers SET online=0, location=NULL')
                validate(dst)
            dst.execute('PRAGMA journal_mode=DELETE')
    except BaseException:
        destination.unlink(missing_ok=True)
        for suffix in ('-wal','-shm','-journal'):
            Path(str(destination)+suffix).unlink(missing_ok=True)
        raise
    return destination

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('backup','restore'))
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args=parser.parse_args()
    path=snapshot(args.source,args.destination,restore=args.action=='restore')
    print(f'{args.action} verified: {path}; keep this file private.')
