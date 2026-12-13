"""SQLite persistence and the ledger logic: entitlements, reconciliation, insights, audit trail.

Official records are always simulated here (no government API is reachable); they are flagged and labelled.
"""

from __future__ import annotations

import calendar
import csv
import io
import json
import random
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator, Optional
from zoneinfo import ZoneInfo

from . import config
from .kb import HELPLINE
from .langs import COMMODITIES, LANGS
from .rules import canonical_place

try:
    IST = ZoneInfo("Asia/Kolkata")
except Exception:  # no system tz database (e.g. Windows, minimal images)
    IST = timezone(timedelta(hours=5, minutes=30), "IST")
DEMO_CODE = "HISSA-2048"
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
MAX_MEMBERS = 8
MAX_QTY = 100


class StoreError(ValueError):
    """A user-facing validation problem."""


def now_ist() -> datetime:
    return datetime.now(IST)


def today_ist() -> date:
    return now_ist().date()


SCHEMA = """
CREATE TABLE IF NOT EXISTS households (
  code TEXT PRIMARY KEY, name TEXT NOT NULL, home_state TEXT NOT NULL, card_type TEXT NOT NULL,
  is_demo INTEGER NOT NULL DEFAULT 0, version INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS members (
  id TEXT NOT NULL, household_code TEXT NOT NULL, name TEXT NOT NULL, role TEXT NOT NULL, location TEXT NOT NULL,
  language TEXT NOT NULL, is_home INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (household_code, id));
CREATE TABLE IF NOT EXISTS entitlements (
  household_code TEXT NOT NULL, commodity TEXT NOT NULL, monthly_kg REAL NOT NULL, PRIMARY KEY (household_code, commodity));
CREATE TABLE IF NOT EXISTS official_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT, household_code TEXT NOT NULL, commodity TEXT NOT NULL, quantity REAL NOT NULL,
  location TEXT NOT NULL, transaction_date TEXT NOT NULL, shop_name TEXT NOT NULL, reference TEXT NOT NULL,
  seeded INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reported_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT, household_code TEXT NOT NULL, batch_id TEXT NOT NULL, member_id TEXT NOT NULL,
  member_name TEXT NOT NULL, commodity TEXT NOT NULL, quantity REAL NOT NULL, location TEXT NOT NULL,
  transaction_date TEXT NOT NULL, source_text TEXT NOT NULL, language TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
  seeded INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, voided_at TEXT);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, household_code TEXT NOT NULL, ts TEXT NOT NULL, member_id TEXT,
  type TEXT NOT NULL, data TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS grievances (
  id INTEGER PRIMARY KEY AUTOINCREMENT, household_code TEXT NOT NULL, member_id TEXT, created_at TEXT NOT NULL,
  category TEXT NOT NULL, statement TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_rep ON reported_records (household_code, status, transaction_date);
CREATE INDEX IF NOT EXISTS ix_off ON official_records (household_code, transaction_date);
CREATE INDEX IF NOT EXISTS ix_evt ON events (household_code, id);
"""


def connect() -> sqlite3.Connection:
    Path(config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(config.DB_PATH, timeout=15, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=15000")
    return db


@contextmanager
def tx() -> Iterator[sqlite3.Connection]:
    db = connect()
    try:
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    finally:
        db.close()


@contextmanager
def ro() -> Iterator[sqlite3.Connection]:
    db = connect()
    try:
        yield db
    finally:
        db.close()


def norm_code(code: str | None) -> str:
    return (code or "").strip().upper()


def _rows(db: sqlite3.Connection, sql: str, params: tuple = ()) -> list[dict]:
    return [dict(r) for r in db.execute(sql, params).fetchall()]


def add_months(d: date, n: int) -> date:
    month = d.month - 1 + n
    year, month = d.year + month // 12, month % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


# ───────────────────────────── households ─────────────────────────────
def default_entitlements(card_type: str, persons: int) -> dict[str, float]:
    """NFSA rule of thumb: Antyodaya 35 kg per household, priority 5 kg per person. Rice/wheat split is illustrative."""
    total = 35 if card_type == "AAY" else 5 * max(1, persons)
    rice = round(total * 5 / 7)
    return {"rice": float(rice), "wheat": float(total - rice)}


def _bump(db: sqlite3.Connection, code: str) -> None:
    db.execute("UPDATE households SET version = version + 1 WHERE code=?", (code,))


def _log(db: sqlite3.Connection, code: str, member_id: Optional[str], type_: str, data: dict) -> None:
    db.execute(
        "INSERT INTO events (household_code, ts, member_id, type, data) VALUES (?,?,?,?,?)",
        (code, now_ist().isoformat(timespec="seconds"), member_id, type_, json.dumps(data, ensure_ascii=False)),
    )


def _clean_text(value: Any, label: str, maxlen: int, required: bool = True) -> str:
    value = " ".join(str(value or "").split())
    if required and not value:
        raise StoreError(f"{label} is required")
    if len(value) > maxlen:
        raise StoreError(f"{label} is too long")
    return value


def _member_row(code: str, idx: int, m: dict, is_home: bool) -> tuple:
    language = m.get("language") if m.get("language") in LANGS else "hi"
    return (
        m.get("id") or f"m{idx + 1}", code, _clean_text(m.get("name"), "Member name", 40),
        _clean_text(m.get("role") or "Member", "Role", 24, required=False) or "Member",
        canonical_place(_clean_text(m.get("location"), "Location", 40)), language, 1 if is_home else 0,
    )


def _simulate_official(db: sqlite3.Connection, code: str, members: list[tuple], ent: dict[str, float]) -> None:
    today = today_ist()
    first = today.replace(day=1)
    spots = [m[4] for m in members] or ["Local"]
    plan = [("rice", 0.4, spots[0], today), ("wheat", 0.5, spots[-1], max(first, today - timedelta(days=1)))]
    for commodity, share, place, when in plan:
        kg = round(ent.get(commodity, 0) * share)
        if kg > 0:
            db.execute(
                "INSERT INTO official_records (household_code, commodity, quantity, location, transaction_date, shop_name, reference, seeded, created_at)"
                " VALUES (?,?,?,?,?,?,?,1,?)",
                (code, commodity, float(kg), place, when.isoformat(), f"Demo Fair Price Shop - {place}",
                 f"SIM-{uuid.uuid4().hex[:6].upper()}", now_ist().isoformat()),
            )


def create_household(data: dict) -> str:
    name = _clean_text(data.get("name"), "Household name", 60)
    state = _clean_text(data.get("home_state") or "India", "State", 40, required=False) or "India"
    card = "AAY" if str(data.get("card_type")).upper() == "AAY" else "PHH"
    persons = data.get("persons", 4)
    if not isinstance(persons, int) or not 1 <= persons <= 20:
        raise StoreError("Number of people must be between 1 and 20")
    members = data.get("members") or []
    if not isinstance(members, list) or not 1 <= len(members) <= MAX_MEMBERS:
        raise StoreError(f"Add between 1 and {MAX_MEMBERS} family members")
    with tx() as db:
        if db.execute("SELECT COUNT(*) FROM households").fetchone()[0] >= config.MAX_HOUSEHOLDS:
            raise StoreError("This HISSA server is full")
        for _ in range(20):
            code = "HISSA-" + "".join(random.choices(CODE_ALPHABET, k=5))
            if not db.execute("SELECT 1 FROM households WHERE code=?", (code,)).fetchone():
                break
        db.execute("INSERT INTO households (code, name, home_state, card_type, is_demo, created_at) VALUES (?,?,?,?,0,?)",
                   (code, name, state, card, now_ist().isoformat()))
        rows = [_member_row(code, i, {**m, "id": None}, bool(m.get("is_home"))) for i, m in enumerate(members)]
        db.executemany("INSERT INTO members VALUES (?,?,?,?,?,?,?)", rows)
        ent = default_entitlements(card, persons)
        db.executemany("INSERT INTO entitlements VALUES (?,?,?)", [(code, c, kg) for c, kg in ent.items()])
        if data.get("simulate", True):
            _simulate_official(db, code, rows, ent)
        return code


def get_household(code: str) -> Optional[dict]:
    with ro() as db:
        row = db.execute("SELECT code, name, home_state, card_type, is_demo, version FROM households WHERE code=?", (norm_code(code),)).fetchone()
        return dict(row) if row else None


def get_member(code: str, member_id: str) -> Optional[dict]:
    with ro() as db:
        row = db.execute("SELECT * FROM members WHERE household_code=? AND id=?", (norm_code(code), member_id)).fetchone()
        return dict(row) if row else None


def add_member(code: str, data: dict) -> dict:
    code = norm_code(code)
    with tx() as db:
        if not db.execute("SELECT 1 FROM households WHERE code=?", (code,)).fetchone():
            raise StoreError("Unknown household")
        count = db.execute("SELECT COUNT(*) FROM members WHERE household_code=?", (code,)).fetchone()[0]
        if count >= MAX_MEMBERS:
            raise StoreError(f"A household can have at most {MAX_MEMBERS} members")
        existing = {r[0] for r in db.execute("SELECT id FROM members WHERE household_code=?", (code,)).fetchall()}
        n = count + 1
        while f"m{n}" in existing:
            n += 1
        row = _member_row(code, n - 1, {**data, "id": f"m{n}"}, bool(data.get("is_home")))
        db.execute("INSERT INTO members VALUES (?,?,?,?,?,?,?)", row)
        _log(db, code, row[0], "member_joined", {"name": row[2]})
        _bump(db, code)
        return {"id": row[0], "name": row[2], "role": row[3], "location": row[4], "language": row[5], "is_home": bool(row[6])}


def set_entitlements(code: str, values: dict) -> None:
    code = norm_code(code)
    clean: dict[str, float] = {}
    for commodity, kg in (values or {}).items():
        if commodity not in COMMODITIES:
            raise StoreError("Unknown grain")
        try:
            kg = float(kg)
        except (TypeError, ValueError):
            raise StoreError("Quantity must be a number") from None
        if not 0 <= kg <= 200:
            raise StoreError("Monthly quantity must be between 0 and 200 kg")
        clean[commodity] = round(kg, 2)
    if not clean:
        raise StoreError("Nothing to update")
    with tx() as db:
        if not db.execute("SELECT 1 FROM households WHERE code=?", (code,)).fetchone():
            raise StoreError("Unknown household")
        for commodity, kg in clean.items():
            db.execute("INSERT INTO entitlements VALUES (?,?,?) ON CONFLICT(household_code, commodity) DO UPDATE SET monthly_kg=excluded.monthly_kg", (code, commodity, kg))
        _bump(db, code)


# ───────────────────────────── demo data ─────────────────────────────
def init_db() -> None:
    db = connect()
    try:
        db.executescript(SCHEMA)
    finally:
        db.close()
    refresh_demo()


def refresh_demo() -> None:
    """Create the demo household if missing, then re-date its simulated records relative to today."""
    today = today_ist()
    with tx() as db:
        if not db.execute("SELECT 1 FROM households WHERE code=?", (DEMO_CODE,)).fetchone():
            db.execute("INSERT INTO households (code, name, home_state, card_type, is_demo, created_at) VALUES (?,?,?,?,1,?)",
                       (DEMO_CODE, "Sita Devi Household", "Uttar Pradesh", "AAY", now_ist().isoformat()))
            db.executemany("INSERT INTO members VALUES (?,?,?,?,?,?,?)", [
                ("ramesh", DEMO_CODE, "Ramesh Kumar", "Worker", "Surat", "hi", 0),
                ("sita", DEMO_CODE, "Sita Devi", "Mother", "Ballia", "bho", 1),
            ])
            db.executemany("INSERT INTO entitlements VALUES (?,?,?)", [(DEMO_CODE, "rice", 25.0), (DEMO_CODE, "wheat", 10.0)])
        db.execute("DELETE FROM official_records WHERE household_code=? AND seeded=1", (DEMO_CODE,))
        db.execute("DELETE FROM reported_records WHERE household_code=? AND seeded=1", (DEMO_CODE,))
        created = now_ist().isoformat()

        def official(commodity, qty, place, when, ref):
            db.execute(
                "INSERT INTO official_records (household_code, commodity, quantity, location, transaction_date, shop_name, reference, seeded, created_at)"
                " VALUES (?,?,?,?,?,?,?,1,?)", (DEMO_CODE, commodity, qty, place, when.isoformat(), f"Demo Fair Price Shop - {place}", ref, created))

        def reported(batch, member, name, commodity, qty, place, when):
            db.execute(
                "INSERT INTO reported_records (household_code, batch_id, member_id, member_name, commodity, quantity, location, transaction_date,"
                " source_text, language, seeded, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,1,?)",
                (DEMO_CODE, batch, member, name, commodity, qty, place, when.isoformat(), "simulated history", "hi", created))

        first = today.replace(day=1)
        official("rice", 10.0, "Surat", today, "DEMO-EPOS-1001")
        official("wheat", 5.0, "Ballia", max(first, today - timedelta(days=1)), "DEMO-EPOS-1002")
        # Simulated history: Surat rice is reported 2 kg under the shop record in two of three months.
        for k in (1, 2, 3):
            ms = add_months(first, -k)
            d6, d9, d12 = ms + timedelta(days=5), ms + timedelta(days=8), ms + timedelta(days=11)
            official("rice", 10.0, "Surat", d6, f"DEMO-H{k}-1")
            official("wheat", 5.0, "Surat", d9, f"DEMO-H{k}-2")
            official("rice", 15.0, "Ballia", d12, f"DEMO-H{k}-3")
            official("wheat", 5.0, "Ballia", d12, f"DEMO-H{k}-4")
            reported(f"seed-{k}-a", "ramesh", "Ramesh Kumar", "rice", 8.0 if k < 3 else 10.0, "Surat", d6)
            reported(f"seed-{k}-b", "ramesh", "Ramesh Kumar", "wheat", 5.0, "Surat", d9)
            reported(f"seed-{k}-c", "sita", "Sita Devi", "rice", 15.0, "Ballia", d12)
            reported(f"seed-{k}-c", "sita", "Sita Devi", "wheat", 5.0, "Ballia", d12)
        _bump(db, DEMO_CODE)


def reset_household(code: str) -> None:
    """Remove entries made during use. Simulated seed data (including the demo history) is kept."""
    code = norm_code(code)
    with tx() as db:
        if not db.execute("SELECT 1 FROM households WHERE code=?", (code,)).fetchone():
            raise StoreError("Unknown household")
        db.execute("DELETE FROM reported_records WHERE household_code=? AND seeded=0", (code,))
        db.execute("DELETE FROM official_records WHERE household_code=? AND seeded=0", (code,))
        db.execute("DELETE FROM events WHERE household_code=?", (code,))
        _bump(db, code)


def add_official(code: str, data: dict) -> dict:
    """Demo tool: let a tester play the role of the fair price shop's ePoS feed."""
    if not config.DEMO_TOOLS:
        raise StoreError("Demo tools are disabled")
    code = norm_code(code)
    commodity = data.get("commodity")
    if commodity not in COMMODITIES:
        raise StoreError("Unknown grain")
    try:
        qty = float(data.get("quantity"))
        when = date.fromisoformat(str(data.get("transaction_date") or today_ist().isoformat()))
    except (TypeError, ValueError):
        raise StoreError("Check the quantity and date") from None
    if not 0 < qty <= 200:
        raise StoreError("Quantity must be between 0 and 200 kg")
    place = canonical_place(_clean_text(data.get("location"), "Location", 40))
    with tx() as db:
        if not db.execute("SELECT 1 FROM households WHERE code=?", (code,)).fetchone():
            raise StoreError("Unknown household")
        db.execute(
            "INSERT INTO official_records (household_code, commodity, quantity, location, transaction_date, shop_name, reference, seeded, created_at)"
            " VALUES (?,?,?,?,?,?,?,0,?)",
            (code, commodity, qty, place, when.isoformat(), f"Demo Fair Price Shop - {place}", f"SIM-{uuid.uuid4().hex[:6].upper()}", now_ist().isoformat()))
        _log(db, code, None, "official_simulated", {"commodity": commodity, "quantity": qty, "location": place})
        _bump(db, code)
    return {"commodity": commodity, "quantity": qty, "location": place}


# ───────────────────────────── reconciliation ─────────────────────────────
def reconcile(reported: list[dict], official: list[dict]) -> dict[int, dict]:
    """Match each family report to at most one official record (same grain and place, within 2 days)."""
    used: set[int] = set()
    out: dict[int, dict] = {}
    for r in sorted(reported, key=lambda x: (x["transaction_date"], x["id"])):
        best = None
        for o in official:
            if o["id"] in used or o["commodity"] != r["commodity"]:
                continue
            if canonical_place(o["location"]).casefold() != canonical_place(r["location"]).casefold():
                continue
            gap = abs((date.fromisoformat(o["transaction_date"]) - date.fromisoformat(r["transaction_date"])).days)
            if gap > 2:
                continue
            key = (gap, abs(o["quantity"] - r["quantity"]), o["id"])
            if best is None or key < best[0]:
                best = (key, o)
        if best is None:
            out[r["id"]] = {"status": "awaiting"}
            continue
        o = best[1]
        used.add(o["id"])
        diff = round(r["quantity"] - o["quantity"], 3)
        out[r["id"]] = {
            "status": "matched" if abs(diff) < 0.001 else "differs", "official_id": o["id"],
            "official_quantity": o["quantity"], "difference": diff, "shop": o["shop_name"],
        }
    return out


def _month_totals(official: list[dict], reported: list[dict], month: str) -> dict[str, dict[str, float]]:
    totals: dict[str, dict[str, float]] = {}
    for kind, rows in (("official", official), ("reported", reported)):
        for r in rows:
            if r["transaction_date"].startswith(month):
                totals.setdefault(r["commodity"], {"official": 0.0, "reported": 0.0})[kind] += r["quantity"]
    return totals


# ───────────────────────────── state ─────────────────────────────
def get_state(code: str) -> Optional[dict]:
    code = norm_code(code)
    today = today_ist()
    month = today.strftime("%Y-%m")
    with ro() as db:
        hh = db.execute("SELECT code, name, home_state, card_type, is_demo, version FROM households WHERE code=?", (code,)).fetchone()
        if not hh:
            return None
        members = _rows(db, "SELECT id, name, role, location, language, is_home FROM members WHERE household_code=? ORDER BY rowid", (code,))
        ent = {r["commodity"]: r["monthly_kg"] for r in _rows(db, "SELECT commodity, monthly_kg FROM entitlements WHERE household_code=?", (code,))}
        official = _rows(db, "SELECT id, commodity, quantity, location, transaction_date, shop_name, reference, seeded FROM official_records WHERE household_code=? ORDER BY transaction_date DESC, id DESC", (code,))
        reported = _rows(db, "SELECT id, batch_id, member_id, member_name, commodity, quantity, location, transaction_date, language, seeded, created_at FROM reported_records WHERE household_code=? AND status='active' ORDER BY transaction_date DESC, id DESC", (code,))
        removed = db.execute("SELECT COUNT(DISTINCT batch_id) FROM reported_records WHERE household_code=? AND status='voided'", (code,)).fetchone()[0]
        events = _rows(db, "SELECT id, ts, member_id, type, data FROM events WHERE household_code=? ORDER BY id DESC LIMIT 25", (code,))

    matches = reconcile(reported, official)
    for r in reported:
        r["match"] = matches[r["id"]]
    names = {m["id"]: m["name"] for m in members}
    for e in events:
        e["data"] = json.loads(e["data"] or "{}")
        e["member_name"] = names.get(e["member_id"])

    totals = _month_totals(official, reported, month)
    balances: dict[str, dict] = {}
    for c in [c for c in COMMODITIES if ent.get(c, 0) > 0 or c in totals]:
        e = float(ent.get(c, 0))
        o, f = totals.get(c, {}).get("official", 0.0), totals.get(c, {}).get("reported", 0.0)
        top = max(o, f)
        balances[c] = {
            "entitlement": e, "official_issued": o, "official_remaining": max(0.0, e - o), "family_reported": f,
            "family_remaining": max(0.0, e - f), "safe_to_collect": max(0.0, e - top), "over_by": max(0.0, top - e),
        }
    last_day = calendar.monthrange(today.year, today.month)[1]
    days_left = (date(today.year, today.month, last_day) - today).days

    return {
        "version": hh["version"],
        "household": {"code": hh["code"], "name": hh["name"], "home_state": hh["home_state"], "card_type": hh["card_type"], "is_demo": bool(hh["is_demo"])},
        "members": members,
        "commodities": [{"key": c, "entitlement": ent[c]} for c in COMMODITIES if ent.get(c, 0) > 0],
        "period": {"month": month, "today": today.isoformat(), "days_left": days_left},
        "balances": balances,
        "official": official[:120],
        "reported": reported[:150],
        "removed_count": removed,
        "insights": _insights(balances, reported, official, matches, today, days_left, month),
        "chart": _chart(ent, official, reported, today),
        "activity": events,
        "data_mode": "SIMULATED DEMO DATA - NOT CONNECTED TO GOVERNMENT SYSTEMS",
    }


def _insights(balances, reported, official, matches, today, days_left, month) -> list[dict]:
    out: list[dict] = []
    safe_items = [{"commodity": c, "quantity": b["safe_to_collect"]} for c, b in balances.items() if b["safe_to_collect"] > 0 and b["entitlement"] > 0]
    entitled = [b for b in balances.values() if b["entitlement"] > 0]
    if entitled and not safe_items:
        out.append({"id": "all_collected", "level": "ok"})
    elif safe_items and days_left <= 7:
        out.append({"id": "month_end", "level": "warn", "days": days_left, "items": safe_items})
    for c, b in balances.items():
        if b["over_by"] > 0.001:
            out.append({"id": "over", "level": "warn", "commodity": c, "over": round(b["over_by"], 2)})
    cutoff = (today - timedelta(days=120)).isoformat()
    groups: dict[tuple, dict] = {}
    for r in reported:
        m = matches[r["id"]]
        if m["status"] == "awaiting" or r["transaction_date"] < cutoff:
            continue
        g = groups.setdefault((canonical_place(r["location"]), r["commodity"]), {"checked": 0, "diffs": []})
        g["checked"] += 1
        if m["status"] == "differs":
            g["diffs"].append(m["difference"])
    for (place, commodity), g in groups.items():
        if len(g["diffs"]) >= 2 and all(d < 0 for d in g["diffs"]):
            out.append({"id": "pattern", "level": "warn", "location": place, "commodity": commodity, "count": len(g["diffs"]),
                        "checked": g["checked"], "avg": round(sum(abs(d) for d in g["diffs"]) / len(g["diffs"]), 2)})
    awaiting = sum(1 for r in reported if r["transaction_date"].startswith(month) and matches[r["id"]]["status"] == "awaiting")
    if awaiting:
        out.append({"id": "awaiting", "level": "info", "count": awaiting})
    cur = [matches[r["id"]]["status"] for r in reported if r["transaction_date"].startswith(month) and matches[r["id"]]["status"] != "awaiting"]
    if cur and "differs" not in cur:
        out.append({"id": "all_match", "level": "ok"})
    return out


def _chart(ent: dict, official: list[dict], reported: list[dict], today: date) -> list[dict]:
    total_ent = sum(ent.values())
    out = []
    for k in range(5, -1, -1):
        m = add_months(today.replace(day=1), -k).strftime("%Y-%m")
        out.append({
            "month": m, "entitlement": total_ent,
            "official": round(sum(r["quantity"] for r in official if r["transaction_date"].startswith(m)), 2),
            "reported": round(sum(r["quantity"] for r in reported if r["transaction_date"].startswith(m)), 2),
        })
    return out


# ───────────────────────────── collections ─────────────────────────────
def normalise_items(raw: Any) -> list[dict]:
    if not isinstance(raw, list) or not raw:
        raise StoreError("The collection has no ration items")
    merged: dict[str, float] = {}
    for item in raw:
        if not isinstance(item, dict) or item.get("commodity") not in COMMODITIES:
            raise StoreError("Unknown grain")
        try:
            qty = float(item.get("quantity"))
        except (TypeError, ValueError):
            raise StoreError("Quantity must be a number") from None
        merged[item["commodity"]] = round(merged.get(item["commodity"], 0.0) + qty, 3)
    if any(not 0 < q <= MAX_QTY for q in merged.values()):
        raise StoreError(f"Quantity must be between 0 and {MAX_QTY} kg")
    return [{"commodity": c, "quantity": q} for c, q in merged.items()]


def last_batch(code: str, member_id: Optional[str] = None) -> Optional[dict]:
    """The most recent active entry batch, preferring the speaker's own."""
    with ro() as db:
        for who in ([member_id] if member_id else []) + [None]:
            sql = "SELECT batch_id FROM reported_records WHERE household_code=? AND status='active' AND seeded=0"
            params: list = [norm_code(code)]
            if who:
                sql, params = sql + " AND member_id=?", params + [who]
            row = db.execute(sql + " ORDER BY id DESC LIMIT 1", params).fetchone()
            if row:
                rows = _rows(db, "SELECT id, member_id, member_name, commodity, quantity, location, transaction_date FROM reported_records WHERE household_code=? AND batch_id=? AND status='active' ORDER BY id", (norm_code(code), row["batch_id"]))
                return {"batch_id": row["batch_id"], "member_id": rows[0]["member_id"], "member_name": rows[0]["member_name"],
                        "location": rows[0]["location"], "transaction_date": rows[0]["transaction_date"],
                        "items": [{"commodity": r["commodity"], "quantity": r["quantity"]} for r in rows]}
    return None


def check_draft(code: str, member_id: str, items: list[dict], location: str, when: date) -> list[dict]:
    """Warnings shown before a confirmation: over-entitlement and likely duplicates."""
    warnings: list[dict] = []
    state = get_state(code)
    if not state:
        return warnings
    month = when.strftime("%Y-%m")
    official = state["official"]
    reported = state["reported"]
    totals = _month_totals(official, reported, month)
    ent = {c["key"]: c["entitlement"] for c in state["commodities"]}
    for item in items:
        t = totals.get(item["commodity"], {})
        safe = max(0.0, ent.get(item["commodity"], 0.0) - max(t.get("official", 0.0), t.get("reported", 0.0)))
        if item["quantity"] > safe + 0.001:
            warnings.append({"id": "over", "commodity": item["commodity"], "over": round(item["quantity"] - safe, 2)})
    cutoff = now_ist() - timedelta(minutes=10)
    for r in reported:
        if r["member_id"] == member_id and r["transaction_date"] == when.isoformat() and canonical_place(r["location"]) == canonical_place(location):
            try:
                made = datetime.fromisoformat(r["created_at"])
            except ValueError:
                continue
            if made >= cutoff and any(i["commodity"] == r["commodity"] and abs(i["quantity"] - r["quantity"]) < 0.001 for i in items):
                warnings.append({"id": "duplicate"})
                break
    return warnings


def save_collection(code: str, draft: dict) -> dict:
    code = norm_code(code)
    items = normalise_items(draft.get("items"))
    location = canonical_place(_clean_text(draft.get("location"), "Location", 40))
    try:
        when = date.fromisoformat(str(draft.get("transaction_date")))
    except ValueError:
        raise StoreError("Date must be YYYY-MM-DD") from None
    today = today_ist()
    if when > today or (today - when).days > 62:
        raise StoreError("The date must be within the last two months")
    member = get_member(code, str(draft.get("member_id")))
    if not member:
        raise StoreError("Unknown household member")
    source = str(draft.get("source_text", ""))[:500]
    language = draft.get("language") if draft.get("language") in LANGS else "hi"
    batch = uuid.uuid4().hex[:10]
    replaces = draft.get("replaces_batch")
    with tx() as db:
        if not db.execute("SELECT 1 FROM households WHERE code=?", (code,)).fetchone():
            raise StoreError("Unknown household")
        if replaces:
            n = db.execute("UPDATE reported_records SET status='voided', voided_at=? WHERE household_code=? AND batch_id=? AND status='active'",
                           (now_ist().isoformat(), code, str(replaces))).rowcount
            if not n:
                raise StoreError("The entry to change no longer exists")
        ids = []
        for item in items:
            cur = db.execute(
                "INSERT INTO reported_records (household_code, batch_id, member_id, member_name, commodity, quantity, location, transaction_date,"
                " source_text, language, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (code, batch, member["id"], member["name"], item["commodity"], item["quantity"], location, when.isoformat(), source, language, now_ist().isoformat()))
            ids.append(cur.lastrowid)
        _log(db, code, member["id"], "collection_corrected" if replaces else "collection_recorded",
             {"items": items, "location": location, "date": when.isoformat()})
        _bump(db, code)
    state = get_state(code)
    by_id = {r["id"]: r for r in state["reported"]}
    rows = [{"id": i, "commodity": by_id[i]["commodity"], "quantity": by_id[i]["quantity"], "match": by_id[i]["match"]} for i in ids if i in by_id]
    return {"batch_id": batch, "items": rows, "location": location, "member_id": member["id"]}


def void_batch(code: str, batch_id: str, member_id: Optional[str] = None) -> list[dict]:
    code = norm_code(code)
    with tx() as db:
        rows = _rows(db, "SELECT commodity, quantity FROM reported_records WHERE household_code=? AND batch_id=? AND status='active' AND seeded=0", (code, batch_id))
        if not rows:
            raise StoreError("That entry was not found")
        db.execute("UPDATE reported_records SET status='voided', voided_at=? WHERE household_code=? AND batch_id=? AND status='active'", (now_ist().isoformat(), code, batch_id))
        _log(db, code, member_id, "collection_removed", {"items": rows})
        _bump(db, code)
    return rows


# ───────────────────────────── grievance & export ─────────────────────────────
CATEGORY_LABELS = {
    "short": "Received less than the entitled quantity", "refused": "Ration refused or not given", "machine": "ePoS / biometric machine problem",
    "closed": "Fair price shop closed", "overcharge": "Asked for extra money", "other": "Other problem at the fair price shop",
}


def build_grievance(code: str, member_id: str, category: str, statement: str) -> Optional[dict]:
    state = get_state(code)
    if not state:
        return None
    category = category if category in CATEGORY_LABELS else "other"
    member = next((m for m in state["members"] if m["id"] == member_id), state["members"][0])
    month = state["period"]["month"]
    mismatches = []
    for r in state["reported"]:
        m = r["match"]
        if m["status"] == "differs" and r["transaction_date"] >= (today_ist() - timedelta(days=60)).isoformat():
            mismatches.append({
                "commodity": r["commodity"], "location": r["location"], "date": r["transaction_date"], "official": m["official_quantity"],
                "reported": r["quantity"], "shop": m["shop"],
            })
    lines = [
        f"HISSA complaint summary, prepared {today_ist().isoformat()}",
        f"Household: {state['household']['name']} ({state['household']['home_state']}) | Caller: {member['name']}",
        f"Issue: {CATEGORY_LABELS[category]}",
    ]
    if statement.strip():
        lines.append(f'In the caller\'s words: "{statement.strip()[:300]}"')
    if mismatches:
        lines.append("Differences between the family's report and the shop's record (to be verified):")
        for x in mismatches[:6]:
            diff = round(x["reported"] - x["official"], 2)
            lines.append(f"- {x['commodity'].title()} at {x['location']} on {x['date']}: shop record {x['official']:g} kg, family reported {x['reported']:g} kg ({abs(diff):g} kg {'less' if diff < 0 else 'more'})")
    else:
        lines.append("No difference between family reports and the available shop records this period.")
    bal = state["balances"]
    if bal:
        lines.append(f"This month ({month}): " + "; ".join(f"{c} {b['family_reported']:g} of {b['entitlement']:g} kg reported" for c, b in bal.items() if b["entitlement"] > 0))
    lines.append("Please keep the ePoS receipt and note the shop name, date and time.")
    lines.append(f"Helpline {HELPLINE['toll_free']} (toll-free) | Anna Sahayata IVRS {HELPLINE['ivrs']} | WhatsApp {HELPLINE['whatsapp']}")
    lines.append("This is a family-reported summary, not proof. It is meant to help the call.")
    return {"category": category, "title": CATEGORY_LABELS[category], "lines": lines, "text": "\n".join(lines), "mismatches": mismatches, "helpline": HELPLINE}


def save_grievance(code: str, member_id: str, category: str, statement: str) -> None:
    code = norm_code(code)
    with tx() as db:
        db.execute("INSERT INTO grievances (household_code, member_id, created_at, category, statement) VALUES (?,?,?,?,?)",
                   (code, member_id, now_ist().isoformat(), category, statement[:500]))
        _log(db, code, member_id, "grievance_prepared", {"category": category})
        _bump(db, code)


def export_csv(code: str) -> Optional[str]:
    state = get_state(code)
    if not state:
        return None
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["type", "date", "grain", "kg", "place", "who_or_shop", "check", "difference_kg"])
    for r in sorted(state["reported"], key=lambda x: x["transaction_date"]):
        w.writerow(["family_reported", r["transaction_date"], r["commodity"], r["quantity"], r["location"], r["member_name"], r["match"]["status"], r["match"].get("difference", "")])
    for o in sorted(state["official"], key=lambda x: x["transaction_date"]):
        w.writerow(["official_simulated", o["transaction_date"], o["commodity"], o["quantity"], o["location"], o["shop_name"], "", ""])
    return buf.getvalue()
