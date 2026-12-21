"""Local, dependency-free tests for the snapshot and audit validation step."""
import hashlib
from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from scripts.docker_prepare import snapshot
from scripts.migrate_sqlite_postgres import read_snapshot, verify_audit, AUDIT_FIELDS

class TestMigration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src=Path(self.tmp.name)/"original.db"
        self.dst=Path(self.tmp.name)/"snapshot.sqlite3"
        with closing(sqlite3.connect(self.src)) as db, db:
            db.executescript("""
            CREATE TABLE users(id INTEGER PRIMARY KEY,active INTEGER,is_demo INTEGER,role TEXT,totp_enabled INTEGER);
            INSERT INTO users VALUES (1,1,0,'administrator',1);
            CREATE TABLE alerts(id INTEGER PRIMARY KEY,transaction_id TEXT);
            INSERT INTO alerts VALUES (1,'TX-00016');
            CREATE TABLE alert_events(id INTEGER PRIMARY KEY,alert_id INTEGER REFERENCES alerts(id));
            INSERT INTO alert_events VALUES (1,1);
            CREATE TABLE sessions(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id));
            INSERT INTO sessions VALUES (1,1);
            CREATE TABLE audit_log(id INTEGER PRIMARY KEY,ts TEXT,actor TEXT,role TEXT,action TEXT,resource TEXT,outcome TEXT,correlation_id TEXT,prev_hash TEXT,hash TEXT);
            """)
            fields=["2026-12-21","system","","alert.create","alert:1","success",""]
            prev="0"*64
            h=hashlib.sha256("|".join([prev]+fields).encode()).hexdigest()
            db.execute("INSERT INTO audit_log VALUES (?,?,?,?,?,?,?,?,?,?)",[1]+fields+[prev,h])
    def test_snapshot_and_audit(self):
        initial=self.src.read_bytes()
        snapshot(self.src,self.dst)
        rows=read_snapshot(self.dst)
        self.assertEqual(rows["alerts"][0]["transaction_id"],"TX-00016")
        self.assertEqual(len(rows["users"]),1)
        verify_audit(rows["audit_log"])
        self.assertEqual(initial,self.src.read_bytes())
    def test_no_overwrite(self):
        snapshot(self.src,self.dst)
        before=self.dst.read_bytes()
        with self.assertRaises(RuntimeError):
            snapshot(self.src,self.dst)
        self.assertEqual(before,self.dst.read_bytes())
    def test_tamper_detected(self):
        snapshot(self.src,self.dst)
        rows=read_snapshot(self.dst)
        rows["audit_log"][0]["action"]="tampered"
        with self.assertRaises(RuntimeError):
            verify_audit(rows["audit_log"])
    def test_missing_admin_rejected(self):
        with closing(sqlite3.connect(self.src)) as db, db:
            db.execute("UPDATE users SET active=0")
        with self.assertRaises(RuntimeError):
            snapshot(self.src,self.dst)
        self.assertFalse(self.dst.exists())
if __name__=="__main__":unittest.main(verbosity=2)
