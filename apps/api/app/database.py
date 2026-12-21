"""Base SQLite : alertes et notes d'investigation."""
from datetime import datetime, timezone

from sqlalchemy import ForeignKey, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from apps.api.app.config import DATABASE_URL

engine = create_engine(DATABASE_URL, **({"connect_args": {"check_same_thread": False, "timeout": 30}} if DATABASE_URL.startswith("sqlite:") else {"pool_pre_ping": True}))
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Base(DeclarativeBase):
    pass


class Alert(Base):
    """La prédiction du modèle (score) est séparée de la décision humaine (status)."""
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[str] = mapped_column(unique=True, index=True)
    amount: Mapped[float]
    score: Mapped[float]
    risk_level: Mapped[str]
    status: Mapped[str] = mapped_column(default="new")
    assignee: Mapped[str] = mapped_column(default="")
    resolution: Mapped[str] = mapped_column(default="")  # confirmed_fraud | false_positive (seulement si resolved)
    reason: Mapped[str] = mapped_column(default="")
    created_at: Mapped[str] = mapped_column(default=now)
    events: Mapped[list["AlertEvent"]] = relationship(
        cascade="all, delete-orphan", order_by="AlertEvent.id", lazy="selectin")


class AlertEvent(Base):
    """Historique d'une alerte : création, changement de statut, note."""
    __tablename__ = "alert_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("alerts.id"))
    kind: Mapped[str]
    text: Mapped[str]
    actor: Mapped[str] = mapped_column(default="system")
    created_at: Mapped[str] = mapped_column(default=now)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True, index=True)
    password_hash: Mapped[str]
    role: Mapped[str]
    active: Mapped[bool] = mapped_column(default=True)
    is_demo: Mapped[bool] = mapped_column(default=False)
    failed_attempts: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[str] = mapped_column(default="")
    totp_secret_enc: Mapped[str] = mapped_column(default="")  # chiffré (Fernet), jamais en clair
    totp_enabled: Mapped[bool] = mapped_column(default=False)
    totp_last_step: Mapped[int] = mapped_column(default=0)  # reject previously accepted time steps
    recovery_hashes: Mapped[str] = mapped_column(default="")  # SHA-256 des codes de secours restants, séparés par des virgules
    created_at: Mapped[str] = mapped_column(default=now)


class SessionRow(Base):
    """Seul le hachage du jeton est stocké : une fuite de la base ne donne pas de sessions utilisables."""
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(unique=True, index=True)
    csrf: Mapped[str]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[str] = mapped_column(default=now)
    expires_at: Mapped[str]
    revoked: Mapped[bool] = mapped_column(default=False)
    ip: Mapped[str] = mapped_column(default="")
    last_seen: Mapped[str] = mapped_column(default="")   # expiration par inactivité
    is_demo: Mapped[bool] = mapped_column(default=False)  # session ouverte par l'entrée démo : refusée en production
    mfa_verified: Mapped[bool] = mapped_column(default=False)
    reauth_at: Mapped[str] = mapped_column(default="")   # dernière confirmation du mot de passe (opérations sensibles)


class AuditLog(Base):
    """Journal en ajout seul : chaque ligne contient le hachage de la précédente (chaîne vérifiable)."""
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[str]
    actor: Mapped[str]
    role: Mapped[str]
    action: Mapped[str]
    resource: Mapped[str]
    outcome: Mapped[str]
    correlation_id: Mapped[str]
    prev_hash: Mapped[str]
    hash: Mapped[str]


def _add_missing_columns() -> None:
    """Migration légère pour les bases créées par la version 3.0 (en attendant Alembic, voir KNOWN_LIMITATIONS)."""
    from sqlalchemy import inspect
    inspector = inspect(engine)
    with engine.begin() as connection:
        for table in Base.metadata.sorted_tables:
            if not inspector.has_table(table.name):
                continue
            have = {c["name"] for c in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name not in have:
                    kind = column.type.__class__.__name__
                    ddl = {"String": "TEXT DEFAULT ''", "Boolean": "BOOLEAN DEFAULT FALSE", "Integer": "INTEGER DEFAULT 0"}.get(kind)
                    if ddl is None:
                        raise RuntimeError(f"Migration required for {table.name}.{column.name}")
                    connection.exec_driver_sql(f'ALTER TABLE {table.name} ADD COLUMN {column.name} {ddl}')


def init_db() -> None:
    Base.metadata.create_all(engine)
    _add_missing_columns()
    if engine.dialect.name == "sqlite":
        # Le journal d'audit ne peut être ni modifié ni effacé, même par du code de l'application.
        with engine.begin() as connection:
            for op in ("UPDATE", "DELETE"):
                connection.exec_driver_sql(
                    f"CREATE TRIGGER IF NOT EXISTS audit_no_{op.lower()} BEFORE {op} ON audit_log "
                    f"BEGIN SELECT RAISE(ABORT, 'audit_log est en ajout seul'); END")

    elif engine.dialect.name == "postgresql":
        # Protect against ordinary UPDATE/DELETE/TRUNCATE; DB owners can still disable this.
        with engine.begin() as connection:
            connection.exec_driver_sql("""CREATE OR REPLACE FUNCTION sentinel_audit_append_only()
                RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
                RAISE EXCEPTION 'audit_log is append-only'; END; $$""")
            connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_append_only ON audit_log")
            connection.exec_driver_sql("""CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE OR TRUNCATE
                ON audit_log FOR EACH STATEMENT EXECUTE FUNCTION sentinel_audit_append_only()""")


def get_session():
    with SessionLocal() as session:
        yield session
