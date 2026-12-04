"""Background headline ingestion & deduplicated SQLite storage."""
from __future__ import annotations

import asyncio
import json
import os
import threading

from app.db import get_session, headline_hash, init_db, utc_now_iso
from app.services import nlp_service
from app.services.dedup_service import find_matching_cluster
from app.services.news_service import fetch_headlines

DEFAULT_INGEST_LIMIT = 100
DEFAULT_FETCH_INTERVAL = 300

_ingest_lock = threading.Lock()
_stop_event = threading.Event()
_worker_thread: threading.Thread | None = None
_sub_lock = threading.Lock()
_subscribers: list[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = []


def subscribe_updates(loop: asyncio.AbstractEventLoop) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=32)
    with _sub_lock:
        _subscribers.append((loop, q))
    return q


def unsubscribe_updates(q: asyncio.Queue) -> None:
    with _sub_lock:
        _subscribers[:] = [(lp, sub_q) for lp, sub_q in _subscribers if sub_q is not q]


def notify_updates(payload: dict) -> None:
    msg = json.dumps(payload)
    with _sub_lock:
        subs = list(_subscribers)
    for loop, q in subs:
        try:
            if not loop.is_closed():
                loop.call_soon_threadsafe(lambda qq=q, m=msg: qq.put_nowait(m) if not qq.full() else None)
        except RuntimeError:
            pass


def _ingest_limit() -> int:
    raw = os.getenv("INGEST_LIMIT", str(DEFAULT_INGEST_LIMIT)).strip()
    return max(1, int(raw)) if raw else DEFAULT_INGEST_LIMIT


def _fetch_interval() -> int:
    raw = os.getenv("FETCH_INTERVAL_SECONDS", str(DEFAULT_FETCH_INTERVAL)).strip()
    return max(5, int(raw)) if raw else DEFAULT_FETCH_INTERVAL


def count_headlines() -> int:
    with get_session() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM headlines").fetchone()
        return int(row["cnt"]) if row else 0


def run_fetch_cycle(limit: int | None = None, headlines: list[dict] | None = None) -> int:
    """Fetch headlines, classify only unseen ones, and persist atomically.

    Returns the number of newly inserted headlines.
    """
    effective_limit = _ingest_limit() if limit is None else limit
    raw_items = headlines if headlines is not None else fetch_headlines()
    clean_items = [h for h in raw_items if (h.get("title") or "").strip()]
    if effective_limit is not None:
        clean_items = clean_items[:effective_limit]
    if not clean_items:
        return 0

    with _ingest_lock:
        # Deduplicate within the incoming batch first (preserving order).
        deduped: list[tuple[str, dict]] = []
        seen_batch: set[str] = set()
        for item in clean_items:
            h = headline_hash(item["title"])
            if h not in seen_batch:
                seen_batch.add(h)
                deduped.append((h, item))

        with get_session() as conn:
            placeholders = ",".join("?" for _ in deduped)
            existing_rows = conn.execute(
                f"SELECT hash FROM headlines WHERE hash IN ({placeholders})",
                [h for h, _ in deduped],
            ).fetchall()
            existing_hashes = {row["hash"] for row in existing_rows}
            cluster_reps = [
                (int(row["cid"]), row["title"])
                for row in conn.execute(
                    """
                    SELECT COALESCE(cluster_id, id) AS cid, title
                    FROM headlines
                    ORDER BY id DESC
                    LIMIT 500
                    """
                ).fetchall()
            ]

        pending = [(h, item) for h, item in deduped if h not in existing_hashes]
        if not pending:
            return 0

        classified = nlp_service.classify_many([item["title"].strip() for _, item in pending])
        now = utc_now_iso()
        inserted = 0

        with get_session() as conn:
            for (h, item), cls in zip(pending, classified):
                title = item["title"].strip()
                matched_cid = find_matching_cluster(title, cluster_reps)
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO headlines (title, source, url, published_at, fetched_at, hash, cluster_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        title,
                        (item.get("source") or "").strip(),
                        (item.get("url") or "").strip(),
                        (item.get("time") or "recent").strip(),
                        now,
                        h,
                        matched_cid,
                    ),
                )
                if cur.rowcount == 1:
                    row_id = cur.lastrowid
                    cid = matched_cid if matched_cid is not None else row_id
                    if matched_cid is None:
                        conn.execute("UPDATE headlines SET cluster_id = ? WHERE id = ?", (cid, row_id))
                        cluster_reps.append((cid, title))
                    model_name = nlp_service.OLLAMA_MODEL if cls["method"] == "ollama" else "rules"
                    conn.execute(
                        """
                        INSERT INTO classifications (headline_id, risk, category, country, method, model, explanation, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            row_id,
                            cls["risk"],
                            cls["category"],
                            cls["country"],
                            cls["method"],
                            model_name,
                            cls.get("explanation", ""),
                            now,
                        ),
                    )
                    inserted += 1

        if inserted > 0:
            notify_updates({"inserted": inserted, "at": now})
            try:
                from app.services.alert_service import evaluate_alerts
                evaluate_alerts(since=now)
            except Exception as exc:
                print(f"[Alerts] evaluation failed: {exc}")

        return inserted


def _scheduler_loop() -> None:
    if count_headlines() == 0:
        try:
            run_fetch_cycle()
        except Exception as e:
            print(f"[Ingestion] initial fetch failed: {e}")

    while not _stop_event.wait(_fetch_interval()):
        try:
            run_fetch_cycle()
        except Exception as e:
            print(f"[Ingestion] periodic fetch failed: {e}")


def start_scheduler() -> None:
    global _worker_thread
    init_db()
    if _worker_thread and _worker_thread.is_alive():
        return
    _stop_event.clear()
    _worker_thread = threading.Thread(target=_scheduler_loop, daemon=True, name="supplyguard-ingestion")
    _worker_thread.start()


def stop_scheduler() -> None:
    _stop_event.set()
    if _worker_thread and _worker_thread.is_alive():
        _worker_thread.join(timeout=2.0)
