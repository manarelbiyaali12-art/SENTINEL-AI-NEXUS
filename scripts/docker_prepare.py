"""Prepare a read-only consistent SQLite snapshot and local Docker credentials."""
import os
import re
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENVFILE = ROOT / ".env.sentinel-docker"
PRIVATE = ROOT / ".sentinel-docker"
SOURCE = ROOT / "sentinel_banking.db"
SNAPSHOT = PRIVATE / "source.sqlite3"

def snapshot(source: Path, destination: Path):
    if not source.is_file():
        raise RuntimeError("Base SQLite absente : lancer depuis le dossier de ton projet existant.")
    if destination.exists():
        raise RuntimeError("Le snapshot existe deja. Aucun ecrasement.")
    tmp = destination.with_suffix(".tmp")
    if tmp.exists():
        raise RuntimeError("Snapshot temporaire existant : verifier avant de le supprimer.")
    try:
        with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro", uri=True)) as original:
            with closing(sqlite3.connect(tmp)) as copy:
                original.backup(copy)
                if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Integrite SQLite invalide")
                required = {"users", "alerts", "alert_events", "sessions", "audit_log"}
                present = {r[0] for r in copy.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not required <= present:
                    raise RuntimeError("Schema SQLite incomplet")
                count = copy.execute("SELECT count(*) FROM users WHERE active=1 AND is_demo=0 AND role='administrator' AND totp_enabled=1").fetchone()[0]
                if not count:
                    raise RuntimeError("Aucun administrateur MFA actif dans la base SQLite")
        tmp.replace(destination)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise

def prepare():
    if (ROOT / ".workstation-launch.lock").exists():
        raise RuntimeError("Fermer 01_LANCER.bat avant de migrer (verrou du serveur local encore present).")
    PRIVATE.mkdir(exist_ok=True)
    if ENVFILE.exists() and SNAPSHOT.exists():
        print("Configuration Docker et snapshot existants conserves.")
        return
    if ENVFILE.exists() or SNAPSHOT.exists():
        raise RuntimeError("Preparation partielle detectee. Ne pas regenerer la cle; verifier le fichier prive et le snapshot.")
    key = os.getenv("SENTINEL_SECRET_KEY")
    if not key:
        path = ROOT / ".bank_secret_key"
        if not path.is_file():
            raise RuntimeError("Cle MFA .bank_secret_key absente. Ne pas creer une nouvelle cle.")
        key = path.read_text(encoding="ascii").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,256}", key):
        raise RuntimeError("Cle MFA incompatible avec le format local securise; migration manuelle requise.")
    snapshot(SOURCE, SNAPSHOT)
    content = "\n".join(("POSTGRES_PASSWORD="+secrets.token_hex(32),
                         "PGADMIN_PASSWORD="+secrets.token_urlsafe(24),
                         "SENTINEL_SECRET_KEY="+key))+"\n"
    # Use exclusive creation. Never overwrite a previously generated credential.
    fd = os.open(ENVFILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd,"w",encoding="ascii") as f:
        f.write(content)
    print("Snapshot SQLite valide; cle MFA et configuration Docker conservees.")
if __name__ == "__main__":
    try:
        prepare()
    except Exception as exc:
        raise SystemExit(str(exc))
