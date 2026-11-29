"""SQLite persistence and clearly labelled synthetic demo records for HISSA."""

from __future__ import annotations

import os
import sqlite3
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from typing import Any

DB_PATH = os.getenv("HISSA_DB_PATH", "/data/hissa.db")

HOUSEHOLD = {
    "id": "HISSA-2048",
    "name": "Sita Devi Household",
    "state": "Uttar Pradesh",
    "members": [
        {"id": "ramesh", "name": "Ramesh Kumar", "role": "Worker", "location": "Surat", "home": False},
        {"id": "sita", "name": "Sita Devi", "role": "Mother", "location": "Ballia", "home": True},
    ],
    # Illustrative values for the demo, not a statement of legal entitlement.
    "entitlements": {"rice": 25.0, "wheat": 10.0},
}


def _connect() -> sqlite3.Connection:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with _connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS official_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            household_id TEXT NOT NULL,
            commodity TEXT NOT NULL,
            quantity REAL NOT NULL,
            location TEXT NOT NULL,
            transaction_date TEXT NOT NULL,
            shop_name TEXT NOT NULL,
            reference TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS reported_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            household_id TEXT NOT NULL,
            member_id TEXT NOT NULL,
            member_name TEXT NOT NULL,
            commodity TEXT NOT NULL,
            quantity REAL NOT NULL,
            location TEXT NOT NULL,
            transaction_date TEXT NOT NULL,
            source_text TEXT NOT NULL,
            language TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        count = db.execute("SELECT COUNT(*) AS n FROM official_transactions WHERE household_id=?", (HOUSEHOLD["id"],)).fetchone()["n"]
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        if count:
            # Simulated records are re-dated on every start so a persisted database never drifts out of the
            # comparison window (a report is only matched to an official record within 2 days).
            for reference, offset in (("DEMO-EPOS-1001", 0), ("DEMO-EPOS-1002", 1)):
                db.execute(
                    "UPDATE official_transactions SET transaction_date=? WHERE household_id=? AND reference=?",
                    ((today - timedelta(days=offset)).isoformat(), HOUSEHOLD["id"], reference),
                )
        else:
            db.executemany(
                """INSERT INTO official_transactions
                (household_id, commodity, quantity, location, transaction_date, shop_name, reference)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                [
                    (HOUSEHOLD["id"], "rice", 10.0, "Surat", today.isoformat(), "Demo Fair Price Shop - Surat", "DEMO-EPOS-1001"),
                    (HOUSEHOLD["id"], "wheat", 5.0, "Ballia", (today - timedelta(days=1)).isoformat(), "Demo Fair Price Shop - Ballia", "DEMO-EPOS-1002"),
                ],
            )


def _rows(db: sqlite3.Connection, query: str, params: tuple[Any, ...]) -> list[dict]:
    return [dict(row) for row in db.execute(query, params).fetchall()]


def get_state() -> dict:
    with _connect() as db:
        official = _rows(
            db,
            "SELECT id, commodity, quantity, location, transaction_date, shop_name, reference FROM official_transactions WHERE household_id=? ORDER BY transaction_date DESC, id DESC",
            (HOUSEHOLD["id"],),
        )
        reported = _rows(
            db,
            "SELECT id, member_id, member_name, commodity, quantity, location, transaction_date, source_text, language, created_at FROM reported_transactions WHERE household_id=? ORDER BY id DESC",
            (HOUSEHOLD["id"],),
        )

    balances = {}
    for commodity, entitlement in HOUSEHOLD["entitlements"].items():
        official_total = sum(row["quantity"] for row in official if row["commodity"] == commodity)
        reported_total = sum(row["quantity"] for row in reported if row["commodity"] == commodity)
        balances[commodity] = {
            "entitlement": entitlement,
            "official_issued": official_total,
            "official_remaining": max(0.0, entitlement - official_total),
            "family_reported": reported_total,
            "family_reported_remaining": max(0.0, entitlement - reported_total),
        }

    return {
        "household": HOUSEHOLD,
        "balances": balances,
        "official_transactions": official,
        "reported_transactions": reported,
        "data_mode": "SIMULATED DEMO DATA - NOT CONNECTED TO GOVERNMENT SYSTEMS",
    }


def _find_comparison(db: sqlite3.Connection, commodity: str, location: str, transaction_date: str) -> dict | None:
    rows = db.execute(
        """SELECT id, quantity, location, transaction_date, shop_name, reference
           FROM official_transactions
           WHERE household_id=? AND commodity=?
           ORDER BY ABS(julianday(transaction_date) - julianday(?)) ASC, id DESC""",
        (HOUSEHOLD["id"], commodity, transaction_date),
    ).fetchall()
    for row in rows:
        if row["location"].lower() == location.lower():
            day_gap = abs((date.fromisoformat(row["transaction_date"]) - date.fromisoformat(transaction_date)).days)
            if day_gap <= 2:
                return dict(row)
    return None


def normalise_items(draft: dict) -> list[dict]:
    """Validate the ration items of a draft and merge repeats of the same grain.

    Accepts the multi-item shape (``items``) and the legacy single ``commodity``/``quantity`` shape.
    """
    raw = draft.get("items")
    if raw is None:
        raw = [{"commodity": draft.get("commodity"), "quantity": draft.get("quantity")}]
    if not isinstance(raw, list) or not raw:
        raise ValueError("The collection has no ration items")

    merged: dict[str, float] = {}
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Each ration item must have a commodity and quantity")
        commodity = item.get("commodity")
        if commodity not in HOUSEHOLD["entitlements"]:
            raise ValueError("Unknown commodity")
        try:
            quantity = float(item.get("quantity"))
        except (TypeError, ValueError):
            raise ValueError("Quantity must be a number") from None
        merged[commodity] = round(merged.get(commodity, 0.0) + quantity, 3)
    for total in merged.values():
        if not 0 < total <= 100:
            raise ValueError("Quantity must be between 0 and 100 kg")
    return [{"commodity": commodity, "quantity": quantity} for commodity, quantity in merged.items()]


def save_reported_collection(draft: dict) -> dict:
    """Save every item of one confirmed collection, or none of them if anything is invalid."""
    items = normalise_items(draft)
    member = next((m for m in HOUSEHOLD["members"] if m["id"] == draft.get("member_id")), None)
    if member is None:
        raise ValueError("Unknown household member")
    location = draft.get("location")
    if not isinstance(location, str) or not location.strip():
        raise ValueError("Location is required")
    try:
        date.fromisoformat(str(draft.get("transaction_date")))
    except ValueError:
        raise ValueError("Transaction date must be YYYY-MM-DD") from None
    transaction_date = str(draft["transaction_date"])
    source_text = str(draft.get("source_text", ""))
    language = str(draft.get("language", "hi"))

    saved = []
    with _connect() as db:
        for item in items:
            comparison = _find_comparison(db, item["commodity"], location, transaction_date)
            cursor = db.execute(
                """INSERT INTO reported_transactions
                (household_id, member_id, member_name, commodity, quantity, location, transaction_date, source_text, language)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (HOUSEHOLD["id"], member["id"], member["name"], item["commodity"], item["quantity"],
                 location, transaction_date, source_text, language),
            )
            difference = None
            status = "awaiting_official_match"
            if comparison:
                difference = round(abs(float(comparison["quantity"]) - item["quantity"]), 2)
                status = "matched" if difference == 0 else "needs_verification"
            saved.append({
                "id": cursor.lastrowid,
                "status": status,
                "difference": difference,
                "official_match": comparison,
                "reported": {
                    "member_name": member["name"], "commodity": item["commodity"], "quantity": item["quantity"],
                    "location": location, "transaction_date": transaction_date,
                },
            })

    statuses = {entry["status"] for entry in saved}
    overall = next(
        (s for s in ("needs_verification", "awaiting_official_match") if s in statuses), "matched"
    )
    return {"status": overall, "items": saved}


def save_reported_transaction(draft: dict) -> dict:
    """Save a single-item draft and return that item's result."""
    result = save_reported_collection(draft)
    if len(result["items"]) != 1:
        raise ValueError("Use save_reported_collection for multi-item drafts")
    return result["items"][0]


def reset_reported_transactions() -> None:
    with _connect() as db:
        db.execute("DELETE FROM reported_transactions WHERE household_id=?", (HOUSEHOLD["id"],))
