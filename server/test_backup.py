import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from app import Store
from backup import snapshot
from test_api import KEY

class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.source=self.root/'source.sqlite3';self.store=Store(self.source,KEY,lambda _:None)
        with closing(sqlite3.connect(self.source)) as db, db:
            db.execute("INSERT INTO accounts VALUES(1,'YE','700000001')")
            db.execute("INSERT INTO drivers(account_id,profile,status,online,location,updated) VALUES(1,'{}','approved',1,'{}',1)")
            db.execute("INSERT INTO sessions VALUES('session',1,9999999999)")
            db.execute("INSERT INTO otp VALUES('YE','700000001','otp',9999999999,0,0)")
    def test_snapshot_preserves_data_and_private_permissions(self):
        dest=snapshot(self.source,self.root/'backup.sqlite3')
        with closing(sqlite3.connect(dest)) as db:
            self.assertEqual(db.execute('SELECT phone FROM accounts').fetchone()[0],'700000001')
            self.assertEqual(db.execute('SELECT count(*) FROM sessions').fetchone()[0],1)
        self.assertEqual(dest.stat().st_mode & 0o777,0o600)
    def test_restore_invalidates_sessions_and_location(self):
        backup=snapshot(self.source,self.root/'backup.sqlite3')
        dest=snapshot(backup,self.root/'restored.sqlite3',restore=True)
        with closing(sqlite3.connect(dest)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM accounts').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM sessions').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT count(*) FROM otp').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT online,location FROM drivers').fetchone(),(0,None))
        with closing(sqlite3.connect(self.source)) as db:self.assertEqual(db.execute('SELECT count(*) FROM sessions').fetchone()[0],1)
    def test_does_not_overwrite(self):
        dest=self.root/'existing.sqlite3';dest.write_bytes(b'keep')
        with self.assertRaises(FileExistsError):snapshot(self.source,dest)
        self.assertEqual(dest.read_bytes(),b'keep')
        with self.assertRaises(ValueError):snapshot(self.source,self.source)
    def test_invalid_source_does_not_leave_backup(self):
        bad=self.root/'bad.sqlite3';bad.write_text('not a database');dest=self.root/'target.sqlite3'
        with self.assertRaises(sqlite3.DatabaseError):snapshot(bad,dest)
        self.assertFalse(dest.exists())
    def test_unrelated_database_rejected(self):
        bad=self.root/'bad.sqlite3'
        with closing(sqlite3.connect(bad)) as db:db.execute('CREATE TABLE unrelated(id)')
        dest=self.root/'target.sqlite3'
        with self.assertRaises(ValueError):snapshot(bad,dest)
        self.assertFalse(dest.exists())
