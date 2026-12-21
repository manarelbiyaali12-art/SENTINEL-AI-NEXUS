"""One-time, fail-closed import of a frozen Sentinel SQLite snapshot into PostgreSQL."""
import hashlib
import sqlite3
from contextlib import closing
import sys
from pathlib import Path

TABLES = ("users", "alerts", "sessions", "alert_events", "audit_log")
AUDIT_FIELDS = ("ts","actor","role","action","resource","outcome","correlation_id")

def read_snapshot(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("SQLite integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("SQLite foreign key violations")
        return {t:[dict(r) for r in db.execute(f'SELECT * FROM "{t}" ORDER BY id')] for t in TABLES}

def verify_audit(rows):
    prev="0"*64
    for r in rows:
        digest=hashlib.sha256("|".join([prev]+[r[k] for k in AUDIT_FIELDS]).encode()).hexdigest()
        if r["prev_hash"]!=prev or r["hash"]!=digest:
            raise RuntimeError("Audit chain mismatch before migration")
        prev=digest

def run(path):
    from sqlalchemy import select, func, text, Boolean
    from apps.api.app.database import Base, engine, init_db
    from apps.api.app.security import decrypt
    from apps.api.app import config
    if engine.dialect.name!="postgresql":
        raise RuntimeError("Refusing migration into a non-PostgreSQL database")
    if not config.SECRET_KEY:
        raise RuntimeError("Existing MFA key required")
    # Retain immutable source identity; do not reimport into a running database.
    digest=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    init_db()
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(731002)"))
        conn.execute(text("CREATE TABLE IF NOT EXISTS sentinel_migration (id integer PRIMARY KEY CHECK (id=1), source_sha256 text NOT NULL)"))
        existing=conn.execute(text("SELECT source_sha256 FROM sentinel_migration WHERE id=1")).scalar_one_or_none()
        if existing is not None:
            if existing!=digest:
                raise RuntimeError("Different source snapshot; automatic overwrite refused")
            print("Migration deja effectuee. Donnees PostgreSQL conservees.")
            return
        for name in TABLES:
            table=Base.metadata.tables[name]
            if conn.scalar(select(func.count()).select_from(table)):
                raise RuntimeError("PostgreSQL contient deja des donnees; fusion automatique refusee.")
        rows=read_snapshot(path)
        verify_audit(rows["audit_log"])
        admins=[r for r in rows["users"] if r["active"] and not r["is_demo"] and r["role"]=="administrator" and r["totp_enabled"] and config.professional_username(r["username"])]
        if not admins:
            raise RuntimeError("No named active MFA administrator")
        # All encrypted secrets must decrypt with the preserved key; do not log them.
        for user in rows["users"]:
            if user["totp_secret_enc"]:
                try:
                    decrypt(user["totp_secret_enc"])
                except Exception:
                    raise RuntimeError("MFA key mismatch; migration stopped without changing accounts") from None
        for name in TABLES:
            table=Base.metadata.tables[name]
            wanted={c.name for c in table.columns}
            data=rows[name]
            for row in data:
                if set(row)!=wanted:
                    raise RuntimeError(f"Schema mismatch: {name}")
                for c in table.columns:
                    if isinstance(c.type, Boolean):
                        if row[c.name] not in (0,1):
                            raise RuntimeError(f"Invalid boolean: {name}.{c.name}")
                        row[c.name]=bool(row[c.name])
                if name=="sessions":
                    # Preserve session history but require a new login after migration.
                    row["revoked"]=True
            if data:
                conn.execute(table.insert(),data)
            actual=[dict(r) for r in conn.execute(select(table).order_by(table.c.id)).mappings()]
            if actual != data:
                raise RuntimeError(f"Row verification failed: {name}")
            max_id=max((r["id"] for r in data),default=0)
            conn.execute(text("SELECT setval(pg_get_serial_sequence(:t, 'id'), :v, :called)"),
                         {"t":name,"v":max(1,max_id),"called":bool(max_id)})
            print(f"{name}: {len(data)} lignes verifiees")
        conn.execute(text("INSERT INTO sentinel_migration (id,source_sha256) VALUES (1,:sha)"),{"sha":digest})
    print("MIGRATION VALIDEE. Reconnexion MFA necessaire.")
if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("Usage: python -m scripts.migrate_sqlite_postgres SOURCE")
    run(sys.argv[1])
