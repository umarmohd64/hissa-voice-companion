from datetime import date, timedelta

import pytest

from app import store


def draft(member="ramesh", items=None, location="Surat", when=None, **extra):
    return {
        "kind": "collection", "member_id": member, "member_name": "x", "items": items if items is not None else [{"commodity": "rice", "quantity": 8}],
        "location": location, "transaction_date": (when or store.today_ist()).isoformat(), "source_text": "t", "language": "en", **extra,
    }


def test_demo_household_is_seeded_with_simulated_history(db):
    s = store.get_state(store.DEMO_CODE)
    assert s["household"]["is_demo"] and [m["id"] for m in s["members"]] == ["ramesh", "sita"]
    today = store.today_ist()
    assert {(o["commodity"], o["quantity"]) for o in s["official"] if o["transaction_date"] == today.isoformat()} >= {("rice", 10.0)}
    assert s["balances"]["rice"]["official_remaining"] == 15 and s["balances"]["wheat"]["official_remaining"] == 5
    assert s["reported"] and all(r["seeded"] for r in s["reported"])
    pattern = [i for i in s["insights"] if i["id"] == "pattern"]
    assert pattern and pattern[0]["location"] == "Surat" and pattern[0]["count"] == 2 and pattern[0]["avg"] == 2


def test_saving_compares_with_the_official_record_one_to_one(db):
    r = store.save_collection(store.DEMO_CODE, draft(items=[{"commodity": "rice", "quantity": 8}, {"commodity": "wheat", "quantity": 5}]))
    by = {i["commodity"]: i["match"] for i in r["items"]}
    assert by["rice"]["status"] == "differs" and by["rice"]["difference"] == -2
    assert by["wheat"]["status"] == "awaiting"  # no wheat record at Surat today
    again = store.save_collection(store.DEMO_CODE, draft(items=[{"commodity": "rice", "quantity": 10}]))
    assert again["items"][0]["match"]["status"] == "awaiting"  # the one official record is already matched


def test_balances_are_per_month_and_safe_to_collect_uses_the_larger_view(db):
    store.save_collection(store.DEMO_CODE, draft(items=[{"commodity": "rice", "quantity": 20}], location="Ballia"))
    b = store.get_state(store.DEMO_CODE)["balances"]["rice"]
    assert b["official_remaining"] == 15 and b["family_remaining"] == 5 and b["safe_to_collect"] == 5 and b["over_by"] == 0


def test_next_month_starts_fresh(db, monkeypatch):
    store.save_collection(store.DEMO_CODE, draft())
    nxt = store.add_months(store.today_ist().replace(day=1), 1)
    monkeypatch.setattr(store, "today_ist", lambda: nxt)
    b = store.get_state(store.DEMO_CODE)["balances"]["rice"]
    assert b["official_issued"] == 0 and b["family_reported"] == 0 and b["safe_to_collect"] == 25


def test_undo_is_soft_and_correction_replaces_atomically(db):
    first = store.save_collection(store.DEMO_CODE, draft())
    fixed = store.save_collection(store.DEMO_CODE, draft(items=[{"commodity": "rice", "quantity": 6}], replaces_batch=first["batch_id"]))
    s = store.get_state(store.DEMO_CODE)
    mine = [r for r in s["reported"] if not r["seeded"]]
    assert [r["quantity"] for r in mine] == [6] and s["removed_count"] == 1
    store.void_batch(store.DEMO_CODE, fixed["batch_id"])
    assert not [r for r in store.get_state(store.DEMO_CODE)["reported"] if not r["seeded"]]
    with pytest.raises(store.StoreError):
        store.void_batch(store.DEMO_CODE, fixed["batch_id"])
    with pytest.raises(store.StoreError):
        store.save_collection(store.DEMO_CODE, draft(replaces_batch="nope"))


def test_invalid_item_saves_nothing(db):
    bad = draft(items=[{"commodity": "rice", "quantity": 8}, {"commodity": "wheat", "quantity": 500}])
    with pytest.raises(store.StoreError):
        store.save_collection(store.DEMO_CODE, bad)
    assert not [r for r in store.get_state(store.DEMO_CODE)["reported"] if not r["seeded"]]


@pytest.mark.parametrize("patch", [
    {"transaction_date": (date.today() + timedelta(days=3)).isoformat()},
    {"transaction_date": "2020-01-01"}, {"transaction_date": "not-a-date"}, {"member_id": "ghost"}, {"location": ""},
    {"items": [{"commodity": "gold", "quantity": 1}]}, {"items": []}, {"items": [{"commodity": "rice", "quantity": "x"}]},
])
def test_bad_drafts_are_rejected(db, patch):
    with pytest.raises(store.StoreError):
        store.save_collection(store.DEMO_CODE, draft(**patch))


def test_warnings_for_over_collection_and_duplicates(db):
    w = store.check_draft(store.DEMO_CODE, "ramesh", [{"commodity": "rice", "quantity": 30}], "Surat", store.today_ist())
    assert w == [{"id": "over", "commodity": "rice", "over": 15.0}]
    store.save_collection(store.DEMO_CODE, draft())
    w = store.check_draft(store.DEMO_CODE, "ramesh", [{"commodity": "rice", "quantity": 8}], "Surat", store.today_ist())
    assert any(x["id"] == "duplicate" for x in w)


def test_create_household_with_entitlement_rules_and_simulated_feed(db):
    code = store.create_household({
        "name": "Kumar family", "home_state": "Bihar", "card_type": "PHH", "persons": 4, "simulate": True,
        "members": [{"name": "Raj", "role": "Worker", "location": "surat", "language": "gu"}, {"name": "Mina", "location": "Patna", "is_home": True}],
    })
    s = store.get_state(code)
    assert code.startswith("HISSA-") and not s["household"]["is_demo"]
    assert {c["key"]: c["entitlement"] for c in s["commodities"]} == {"rice": 14.0, "wheat": 6.0}  # 4 people x 5 kg
    assert s["members"][0]["location"] == "Surat" and s["members"][0]["language"] == "gu"
    assert s["official"] and all(o["seeded"] for o in s["official"])
    assert store.default_entitlements("AAY", 1) == {"rice": 25.0, "wheat": 10.0}
    store.set_entitlements(code, {"sugar": 1, "rice": 20})
    assert {c["key"] for c in store.get_state(code)["commodities"]} == {"rice", "wheat", "sugar"}
    with pytest.raises(store.StoreError):
        store.set_entitlements(code, {"rice": 999})


def test_household_validation(db):
    with pytest.raises(store.StoreError):
        store.create_household({"name": "", "members": [{"name": "a", "location": "b"}]})
    with pytest.raises(store.StoreError):
        store.create_household({"name": "x", "members": []})
    code = store.create_household({"name": "x", "members": [{"name": "a", "location": "b"}], "simulate": False})
    assert not store.get_state(code)["official"]
    for i in range(7):
        store.add_member(code, {"name": f"m{i}", "location": "Pune"})
    with pytest.raises(store.StoreError):
        store.add_member(code, {"name": "one too many", "location": "Pune"})


def test_stale_demo_records_are_redated_on_restart(db, monkeypatch):
    import sqlite3
    from app import config

    with sqlite3.connect(config.DB_PATH) as c:
        c.execute("UPDATE official_records SET transaction_date='2026-01-01' WHERE household_code=?", (store.DEMO_CODE,))
    store.init_db()
    saved = store.save_collection(store.DEMO_CODE, draft())
    assert saved["items"][0]["match"]["status"] == "differs"


def test_reset_keeps_simulated_data_and_clears_use(db):
    store.save_collection(store.DEMO_CODE, draft())
    store.add_official(store.DEMO_CODE, {"commodity": "rice", "quantity": 3, "location": "Pune"})
    store.reset_household(store.DEMO_CODE)
    s = store.get_state(store.DEMO_CODE)
    assert all(r["seeded"] for r in s["reported"]) and all(o["seeded"] for o in s["official"]) and not s["activity"]


def test_pattern_needs_two_short_collections_and_grievance_pack_lists_them(db):
    pack = store.build_grievance(store.DEMO_CODE, "ramesh", "short", "He gave me less rice")
    assert pack["category"] == "short" and pack["mismatches"] and "1967" in pack["text"] and "He gave me less rice" in pack["text"]
    assert store.build_grievance(store.DEMO_CODE, "ramesh", "weird", "")["category"] == "other"
    assert "family_reported" in store.export_csv(store.DEMO_CODE)


def test_events_feed_and_version_increase(db):
    v0 = store.get_household(store.DEMO_CODE)["version"]
    store.save_collection(store.DEMO_CODE, draft())
    s = store.get_state(store.DEMO_CODE)
    assert s["version"] > v0 and s["activity"][0]["type"] == "collection_recorded" and s["activity"][0]["member_name"] == "Ramesh Kumar"
