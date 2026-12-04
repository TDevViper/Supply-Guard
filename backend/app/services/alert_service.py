"""Watchlist alert rules, cooldowns, deduplication, and webhook/SMTP delivery."""
from __future__ import annotations

import os
import re
import smtplib
import sqlite3
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import requests

from app.db import get_session, utc_now_iso
from app.services.geo import canonical_country
from app.services.risk_engine import RISK_PRIORITY

_URL_RE = re.compile(r"https?://\S+", re.I)


class NotFoundError(ValueError):
    """Raised when an alert rule does not exist."""


def _parse_iso(raw: str) -> datetime:
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _sanitize_error(err: Exception | str) -> str:
    if isinstance(err, requests.RequestException):
        return f"{type(err).__name__} (delivery failed)"
    msg = _URL_RE.sub("[redacted-url]", str(err))
    for env_key in ("SMTP_PASS", "ALERT_WEBHOOK_URL"):
        secret = os.getenv(env_key, "").strip()
        if secret:
            msg = msg.replace(secret, "[redacted]")
    return msg[:240]


def _row_to_rule(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "region": row["region"],
        "supplier_id": row["supplier_id"],
        "supplier_name": row["supplier_name"] if "supplier_name" in row.keys() else None,
        "min_risk": row["min_risk"],
        "category": row["category"],
        "channel": row["channel"],
        "cooldown_minutes": int(row["cooldown_minutes"]),
        "digest_mode": bool(row["digest_mode"]),
        "enabled": bool(row["enabled"]),
        "last_triggered_at": row["last_triggered_at"],
        "created_at": row["created_at"],
    }


def list_rules() -> list[dict]:
    with get_session() as conn:
        rows = conn.execute(
            """
            SELECT r.*, s.name AS supplier_name
            FROM alert_rules r
            LEFT JOIN suppliers s ON s.id = r.supplier_id
            ORDER BY r.id DESC
            """
        ).fetchall()
    return [_row_to_rule(r) for r in rows]


def create_rule(
    name: str,
    region: str | None = None,
    supplier_id: int | None = None,
    min_risk: str = "high",
    category: str | None = None,
    channel: str = "in_app",
    cooldown_minutes: int = 60,
    digest_mode: bool = False,
    created_at: str | None = None,
) -> dict:
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Alert rule name is required")
    if cooldown_minutes < 0 or cooldown_minutes > 10080:
        raise ValueError("cooldown_minutes must be between 0 and 10080")

    clean_region = canonical_country(region) if (region or "").strip() else None
    now = created_at or utc_now_iso()

    with get_session() as conn:
        if supplier_id is not None:
            sup = conn.execute("SELECT id FROM suppliers WHERE id = ?", (supplier_id,)).fetchone()
            if not sup:
                raise NotFoundError("Referenced supplier not found")

        cur = conn.execute(
            """
            INSERT INTO alert_rules (
                name, region, supplier_id, min_risk, category,
                channel, cooldown_minutes, digest_mode, enabled, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                clean_name,
                clean_region,
                supplier_id,
                min_risk,
                category,
                channel,
                cooldown_minutes,
                1 if digest_mode else 0,
                now,
            ),
        )
        row = conn.execute(
            """
            SELECT r.*, s.name AS supplier_name
            FROM alert_rules r
            LEFT JOIN suppliers s ON s.id = r.supplier_id
            WHERE r.id = ?
            """,
            (cur.lastrowid,),
        ).fetchone()
    return _row_to_rule(row)


def update_rule(
    rule_id: int,
    enabled: bool | None = None,
    cooldown_minutes: int | None = None,
    digest_mode: bool | None = None,
) -> dict:
    with get_session() as conn:
        existing = conn.execute("SELECT * FROM alert_rules WHERE id = ?", (rule_id,)).fetchone()
        if not existing:
            raise NotFoundError("Alert rule not found")
        new_enabled = existing["enabled"] if enabled is None else (1 if enabled else 0)
        new_cd = existing["cooldown_minutes"] if cooldown_minutes is None else cooldown_minutes
        if new_cd < 0 or new_cd > 10080:
            raise ValueError("cooldown_minutes must be between 0 and 10080")
        new_digest = existing["digest_mode"] if digest_mode is None else (1 if digest_mode else 0)

        conn.execute(
            "UPDATE alert_rules SET enabled = ?, cooldown_minutes = ?, digest_mode = ? WHERE id = ?",
            (new_enabled, new_cd, new_digest, rule_id),
        )
        row = conn.execute(
            """
            SELECT r.*, s.name AS supplier_name
            FROM alert_rules r
            LEFT JOIN suppliers s ON s.id = r.supplier_id
            WHERE r.id = ?
            """,
            (rule_id,),
        ).fetchone()
    return _row_to_rule(row)


def delete_rule(rule_id: int) -> None:
    with get_session() as conn:
        cur = conn.execute("DELETE FROM alert_rules WHERE id = ?", (rule_id,))
        if cur.rowcount == 0:
            raise NotFoundError("Alert rule not found")


def list_history(limit: int = 100) -> list[dict]:
    with get_session() as conn:
        rows = conn.execute(
            """
            SELECT h.*, COALESCE(r.name, 'Deleted rule') AS rule_name
            FROM alert_history h
            LEFT JOIN alert_rules r ON r.id = h.rule_id
            ORDER BY h.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def _deliver_webhook(payload: dict, max_attempts: int = 2) -> tuple[str, int, str]:
    url = os.getenv("ALERT_WEBHOOK_URL", "").strip()
    if not url:
        return "failed", 1, "ALERT_WEBHOOK_URL is not configured"
    if not url.startswith(("http://", "https://")):
        return "failed", 1, "ALERT_WEBHOOK_URL must start with http:// or https://"

    last_err = ""
    for attempt in range(1, max_attempts + 1):
        try:
            res = requests.post(url, json=payload, timeout=5.0)
            if res.status_code < 400:
                return "sent", attempt, ""
            last_err = f"Webhook returned HTTP {res.status_code}"
        except requests.RequestException as exc:
            last_err = f"Webhook request error: {_sanitize_error(exc)}"
    return "failed", max_attempts, last_err


def _deliver_email(subject: str, body: str, max_attempts: int = 2) -> tuple[str, int, str]:
    host = os.getenv("SMTP_HOST", "").strip()
    port = int(os.getenv("SMTP_PORT", "587").strip() or "587")
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASS", "").strip()
    recipient = os.getenv("ALERT_EMAIL_TO", "").strip()
    if not host or not recipient:
        return "failed", 1, "SMTP_HOST or ALERT_EMAIL_TO is not configured"

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = user or "supplyguard@localhost"
    msg["To"] = recipient
    msg.set_content(body)

    last_err = ""
    for attempt in range(1, max_attempts + 1):
        try:
            with smtplib.SMTP(host, port, timeout=5.0) as smtp:
                if user and password:
                    smtp.starttls()
                    smtp.login(user, password)
                smtp.send_message(msg)
            return "sent", attempt, ""
        except Exception as exc:
            last_err = f"SMTP error: {_sanitize_error(exc)}"
    return "failed", max_attempts, last_err


def _deliver(channel: str, rule: dict, event: dict) -> tuple[str, int, str]:
    if channel == "in_app":
        return "logged", 1, ""
    if channel == "webhook":
        payload = {
            "rule": rule["name"],
            "risk": event["risk"],
            "category": event["category"],
            "country": event["country"],
            "title": event["title"],
            "text": f"[SupplyGuard {event['risk'].upper()}] {event['country']}: {event['title']}",
        }
        return _deliver_webhook(payload)
    if channel == "email":
        subject = f"[SupplyGuard {event['risk'].upper()}] {event['country']} — {rule['name']}"
        body = (
            f"Rule: {rule['name']}\n"
            f"Risk: {event['risk'].upper()} ({event['category']})\n"
            f"Region: {event['country']}\n"
            f"Headline: {event['title']}\n"
        )
        return _deliver_email(subject, body)
    return "failed", 1, f"Unsupported channel: {channel}"


def _matches_rule(rule: dict, event: dict, supplier_map: dict[int, dict]) -> bool:
    if RISK_PRIORITY.get(event["risk"], 0) < RISK_PRIORITY.get(rule["min_risk"], 3):
        return False
    if rule["category"] and event["category"] != rule["category"]:
        return False

    if rule["supplier_id"] is not None:
        sup = supplier_map.get(rule["supplier_id"])
        if not sup:
            return False
        city_l = (sup.get("city") or "").lower()
        return event["country"] == sup["country"] or (bool(city_l) and city_l in event["title"].lower())

    if rule["region"]:
        return event["country"] == canonical_country(rule["region"])

    return True


def evaluate_alerts(since: str | None = None, now: datetime | None = None) -> dict:
    """Evaluate enabled alert rules against new clustered events."""
    eval_dt = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    eval_iso = eval_dt.isoformat(timespec="seconds")

    with get_session() as conn:
        if since is not None:
            since_dt = _parse_iso(since)
        else:
            row = conn.execute("SELECT value FROM alert_state WHERE key = 'last_evaluated_at'").fetchone()
            since_dt = _parse_iso(row["value"]) if row else (eval_dt - timedelta(hours=24))
        since_iso = since_dt.isoformat(timespec="seconds")

        rules = [
            dict(r) for r in conn.execute("SELECT * FROM alert_rules WHERE enabled = 1 ORDER BY id ASC").fetchall()
        ]
        suppliers = {
            int(s["id"]): dict(s)
            for s in conn.execute("SELECT id, name, country, city FROM suppliers").fetchall()
        }
        events = [
            dict(e)
            for e in conn.execute(
                """
                SELECT h.id AS headline_id, h.title, h.fetched_at,
                       COALESCE(h.cluster_id, h.id) AS cluster_id,
                       c.risk, c.category, c.country
                FROM headlines h
                JOIN classifications c ON c.headline_id = h.id
                WHERE h.id IN (SELECT MIN(id) FROM headlines GROUP BY COALESCE(cluster_id, id))
                ORDER BY h.fetched_at ASC, h.id ASC
                """
            ).fetchall()
        ]
        existing_pairs = {
            (int(r["rule_id"]), r["event_key"])
            for r in conn.execute("SELECT rule_id, event_key FROM alert_history").fetchall()
        }

    new_events = []
    for ev in events:
        try:
            fetched_dt = _parse_iso(ev["fetched_at"])
        except ValueError:
            continue
        if fetched_dt >= since_dt:
            new_events.append((ev, fetched_dt))

    triggered = 0
    suppressed_cooldown = 0
    queued_digest = 0

    for rule in rules:
        rule_created_dt = _parse_iso(rule["created_at"])
        last_trig_dt = _parse_iso(rule["last_triggered_at"]) if rule["last_triggered_at"] else None
        cooldown_td = timedelta(minutes=int(rule["cooldown_minutes"]))

        for ev, fetched_dt in new_events:
            # Rule only fires on events newer than both watermark and rule creation time.
            if fetched_dt < rule_created_dt:
                continue
            if not _matches_rule(rule, ev, suppliers):
                continue

            event_key = f"cluster:{ev['cluster_id']}"
            if (rule["id"], event_key) in existing_pairs:
                continue

            if rule["digest_mode"]:
                status, attempts, error = "digest_pending", 0, ""
                queued_digest += 1
            else:
                if last_trig_dt is not None and (eval_dt - last_trig_dt) < cooldown_td:
                    suppressed_cooldown += 1
                    continue
                status, attempts, error = _deliver(rule["channel"], rule, ev)
                last_trig_dt = eval_dt
                triggered += 1

            with get_session() as conn:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO alert_history (
                        rule_id, headline_id, event_key, risk, category, country,
                        title, channel, status, attempts, error, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rule["id"],
                        ev["headline_id"],
                        event_key,
                        ev["risk"],
                        ev["category"],
                        ev["country"],
                        ev["title"],
                        rule["channel"],
                        status,
                        attempts,
                        error,
                        eval_iso,
                    ),
                )
                if cur.rowcount == 1 and not rule["digest_mode"]:
                    conn.execute(
                        "UPDATE alert_rules SET last_triggered_at = ? WHERE id = ?",
                        (eval_iso, rule["id"]),
                    )
                existing_pairs.add((rule["id"], event_key))

    with get_session() as conn:
        conn.execute(
            """
            INSERT INTO alert_state (key, value) VALUES ('last_evaluated_at', ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (eval_iso,),
        )

    return {
        "since": since_iso,
        "evaluated": len(new_events),
        "triggered": triggered,
        "suppressed_cooldown": suppressed_cooldown,
        "queued_digest": queued_digest,
    }


def flush_digest() -> int:
    """Deliver queued daily-digest alerts as one batched summary per rule."""
    with get_session() as conn:
        rows = conn.execute(
            """
            SELECT h.*, r.name AS rule_name, r.channel AS rule_channel
            FROM alert_history h
            JOIN alert_rules r ON r.id = h.rule_id
            WHERE h.status = 'digest_pending'
            ORDER BY h.rule_id, h.id ASC
            """
        ).fetchall()

    if not rows:
        return 0

    by_rule: dict[int, list[dict]] = {}
    for r in rows:
        by_rule.setdefault(int(r["rule_id"]), []).append(dict(r))

    sent_count = 0
    now = utc_now_iso()
    for rule_id, items in by_rule.items():
        first = items[0]
        summary_lines = [f"• [{it['risk'].upper()}] {it['country']}: {it['title']}" for it in items]
        digest_event = {
            "risk": first["risk"],
            "category": "digest",
            "country": f"{len(items)} event(s)",
            "title": " | ".join(it["title"] for it in items[:3]),
        }
        rule_info = {"name": f"{first['rule_name']} (Daily Digest)"}
        if first["rule_channel"] == "in_app":
            status, attempts, err = "logged", 1, ""
        elif first["rule_channel"] == "webhook":
            status, attempts, err = _deliver_webhook({
                "rule": rule_info["name"],
                "count": len(items),
                "text": f"[SupplyGuard Digest: {first['rule_name']}]\n" + "\n".join(summary_lines),
            })
        elif first["rule_channel"] == "email":
            status, attempts, err = _deliver_email(
                f"[SupplyGuard Daily Digest] {first['rule_name']} ({len(items)} alerts)",
                "\n".join(summary_lines),
            )
        else:
            status, attempts, err = _deliver(first["rule_channel"], rule_info, digest_event)

        ids = [it["id"] for it in items]
        placeholders = ",".join("?" for _ in ids)
        with get_session() as conn:
            conn.execute(
                f"UPDATE alert_history SET status = ?, attempts = ?, error = ? WHERE id IN ({placeholders})",
                [status, attempts, err, *ids],
            )
            conn.execute("UPDATE alert_rules SET last_triggered_at = ? WHERE id = ?", (now, rule_id))
        sent_count += len(ids)

    return sent_count
