"""SQLite persistence layer, session helper, and versioned schema migrations."""
from __future__ import annotations

import hashlib
import os
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).parent / "data" / "supplyguard.sqlite3"
_init_lock = threading.Lock()


def get_db_path() -> Path:
    custom = os.getenv("DATABASE_PATH", "").strip()
    return Path(custom) if custom else DEFAULT_DB_PATH


def headline_hash(title: str) -> str:
    return hashlib.sha256((title or "").strip().lower().encode("utf-8")).hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _migration_1(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS headlines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT '',
            url TEXT NOT NULL DEFAULT '',
            published_at TEXT NOT NULL DEFAULT '',
            fetched_at TEXT NOT NULL,
            hash TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS classifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            headline_id INTEGER NOT NULL UNIQUE REFERENCES headlines(id) ON DELETE CASCADE,
            risk TEXT NOT NULL,
            category TEXT NOT NULL,
            country TEXT NOT NULL,
            method TEXT NOT NULL,
            model TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_headlines_fetched_at ON headlines(fetched_at DESC);
        CREATE INDEX IF NOT EXISTS idx_classifications_country ON classifications(country);
        CREATE INDEX IF NOT EXISTS idx_classifications_risk ON classifications(risk);
        """
    )


def _migration_2(conn: sqlite3.Connection) -> None:
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(headlines)").fetchall()}
    if "cluster_id" not in cols:
        conn.execute("ALTER TABLE headlines ADD COLUMN cluster_id INTEGER")
    conn.execute("UPDATE headlines SET cluster_id = id WHERE cluster_id IS NULL")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_headlines_cluster_id ON headlines(cluster_id)")


def _migration_3(conn: sqlite3.Connection) -> None:
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(classifications)").fetchall()}
    if "explanation" not in cols:
        conn.execute("ALTER TABLE classifications ADD COLUMN explanation TEXT NOT NULL DEFAULT ''")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            headline_id INTEGER NOT NULL REFERENCES headlines(id) ON DELETE CASCADE,
            predicted_risk TEXT NOT NULL,
            predicted_category TEXT NOT NULL,
            predicted_country TEXT NOT NULL,
            corrected_risk TEXT,
            corrected_category TEXT,
            corrected_country TEXT,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )
        """
    )


def _migration_4(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            name_lower TEXT NOT NULL UNIQUE,
            country TEXT NOT NULL,
            city TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'general',
            spend_share REAL NOT NULL CHECK (spend_share >= 0 AND spend_share <= 100),
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS routes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            origin TEXT NOT NULL,
            destination TEXT NOT NULL,
            via_points TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL
        );
        """
    )


def _migration_5(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS alert_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            region TEXT,
            supplier_id INTEGER REFERENCES suppliers(id) ON DELETE CASCADE,
            min_risk TEXT NOT NULL DEFAULT 'high',
            category TEXT,
            channel TEXT NOT NULL DEFAULT 'in_app',
            cooldown_minutes INTEGER NOT NULL DEFAULT 60,
            digest_mode INTEGER NOT NULL DEFAULT 0,
            enabled INTEGER NOT NULL DEFAULT 1,
            last_triggered_at TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS alert_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rule_id INTEGER NOT NULL REFERENCES alert_rules(id) ON DELETE CASCADE,
            headline_id INTEGER NOT NULL REFERENCES headlines(id) ON DELETE CASCADE,
            event_key TEXT NOT NULL,
            risk TEXT NOT NULL,
            category TEXT NOT NULL,
            country TEXT NOT NULL,
            title TEXT NOT NULL,
            channel TEXT NOT NULL,
            status TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 1,
            error TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            UNIQUE(rule_id, event_key)
        );

        CREATE TABLE IF NOT EXISTS alert_state (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )


MIGRATIONS: list[tuple[int, callable]] = [
    (1, _migration_1),
    (2, _migration_2),
    (3, _migration_3),
    (4, _migration_4),
    (5, _migration_5),
]


def _apply_migrations(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_version (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        )
        """
    )
    applied = {row[0] for row in conn.execute("SELECT version FROM schema_version").fetchall()}
    for version, fn in MIGRATIONS:
        if version not in applied:
            fn(conn)
            conn.execute(
                "INSERT INTO schema_version (version, applied_at) VALUES (?, ?)",
                (version, utc_now_iso()),
            )


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(db_path: Path | None = None) -> Path:
    path = db_path or get_db_path()
    with _init_lock:
        conn = _connect(path)
        try:
            with conn:
                _apply_migrations(conn)
        finally:
            conn.close()
    return path


@contextmanager
def get_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = db_path or get_db_path()
    # Recover automatically if the DB file was removed while running.
    if not path.exists():
        init_db(path)
    conn = _connect(path)
    try:
        has_tables = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='headlines'"
        ).fetchone()
        if not has_tables:
            with conn:
                _apply_migrations(conn)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
