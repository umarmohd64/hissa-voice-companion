import re

import pytest

from app.voice_engine import confirmation_intent, parse_voice_command


def _items(result):
    return {item["commodity"]: item["quantity"] for item in result.draft["items"]}


def test_hindi_collection_creates_confirmation_draft():
    result = parse_voice_command(
        "मैंने आज सूरत में 8 किलो चावल लिया है",
        language="hi",
        member_location="Surat",
        member_id="ramesh",
        member_name="Ramesh Kumar",
    )
    assert result.intent == "confirm_collection"
    assert _items(result) == {"rice": 8}
    assert result.draft["location"] == "Surat"


def test_marathi_collection_is_understood():
    result = parse_voice_command(
        "आज मी 5 किलो गहू घेतले",
        language="mr",
        member_location="Ballia",
        member_id="sita",
        member_name="Sita Devi",
    )
    assert result.intent == "confirm_collection"
    assert _items(result) == {"wheat": 5}


@pytest.mark.parametrize("language, utterance", [
    ("en", "I collected 15 kgs of rice and 5 kgs of wheat today."),
    ("en", "wheat 5 kg and rice 15 kg collected"),
    ("en", "I got rice 15 kg, wheat 5 kg"),
    ("en", "I received fifteen kilos of rice and five kilos of wheat"),
    ("hi", "आज मैं 15 किलो चावल और 5 किलो गेहूं लिया।"),
    ("hi", "मैंने 5 किलो गेहूँ और 15 किलो चावल लिया"),
    ("hi", "पंद्रह किलो चावल और पांच किलो गेहूं मिला"),
    ("bho", "आज हम 15 किलो चावल आ 5 किलो गेहूँ लेनी"),
    ("mr", "आज मी 15 किलो तांदूळ आणि 5 किलो गहू घेतले"),
    ("mr", "मला गहू 5 किलो आणि तांदूळ 15 किलो मिळाले"),
])
def test_multiple_items_in_one_utterance_keep_their_own_quantities(language, utterance):
    result = parse_voice_command(utterance, language=language, member_id="sita", member_name="Sita Devi")
    assert result.intent == "confirm_collection"
    assert _items(result) == {"rice": 15, "wheat": 5}
    # The spoken confirmation must carry both quantities, not just the first item.
    assert "15" in result.response and "5" in result.response
    assert len(result.draft["items"]) == 2


def test_unpaired_quantity_is_clarified_instead_of_guessing():
    assert parse_voice_command("I collected 15 kg rice and 5 kg", language="en").intent == "clarify_commodity"
    assert parse_voice_command("I collected 15 kg of rice and wheat", language="en").intent == "clarify_quantity"
    assert parse_voice_command("I collected 15 kg rice in Surat and 5 kg wheat in Ballia", language="en").intent == "clarify"


def test_balance_question_is_not_mistaken_for_a_collection():
    assert parse_voice_command("how much rice do we have left", language="en").intent == "balance"
    assert parse_voice_command("How much ration is left for us this month?", language="en").intent == "balance"


@pytest.mark.parametrize("language", ["hi", "bho", "mr"])
def test_devanagari_replies_contain_no_latin_text(language):
    # Hindi/Marathi voices skip Latin words and read only digits, so spoken replies must be pure Devanagari.
    from app.main import _history_reply, _saved_reply

    spoken = [
        parse_voice_command("15 किलो चावल और 5 किलो गेहूं लिया", language=language, member_id="ramesh", member_name="Ramesh Kumar").response,
        parse_voice_command("मैंने 8 किलो लिया", language=language).response,
        parse_voice_command("15 किलो चावल और गेहूँ लिया", language=language).response,
        parse_voice_command("हमार परिवार के कतना राशन बाकी बा?", language=language).response,
        parse_voice_command("???", language=language).response,
        _history_reply(language, {"reported_transactions": [
            {"commodity": "rice", "quantity": 8, "member_id": "ramesh", "member_name": "Ramesh Kumar", "location": "Surat"}]}),
        _saved_reply(language, {"items": [
            {"status": "needs_verification", "difference": 2, "official_match": {"quantity": 10},
             "reported": {"commodity": "rice", "quantity": 8}},
            {"status": "awaiting_official_match", "difference": None, "official_match": None,
             "reported": {"commodity": "wheat", "quantity": 5}}]}),
    ]
    for text in spoken:
        assert not re.search(r"[A-Za-z]", text), text


def test_bhojpuri_balance_question_is_recognised():
    result = parse_voice_command("हमार परिवार के कतना राशन बाकी बा?", language="bho")
    assert result.intent == "balance"


def test_ambiguous_collection_asks_for_commodity():
    result = parse_voice_command("मैंने 8 किलो लिया", language="hi")
    assert result.intent == "clarify_commodity"


def test_confirmation_phrases():
    assert confirmation_intent("हाँ, दर्ज करो") is True
    assert confirmation_intent("नहीं, रद्द करो") is False
    assert confirmation_intent("maybe later") is None


def test_confirmed_report_is_separate_from_official_record(monkeypatch, tmp_path):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from app import database

    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "hissa-test.db"))
    database.init_db()
    draft = {
        "member_id": "ramesh",
        "member_name": "Ramesh Kumar",
        "commodity": "rice",
        "quantity": 8,
        "location": "Surat",
        "transaction_date": datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat(),
        "source_text": "मैंने आज सूरत में 8 किलो चावल लिया है",
        "language": "hi",
    }
    saved = database.save_reported_transaction(draft)
    state = database.get_state()
    assert saved["status"] == "needs_verification"
    assert saved["difference"] == 2
    assert state["balances"]["rice"]["official_remaining"] == 15
    assert state["balances"]["rice"]["family_reported_remaining"] == 17
    assert len(state["reported_transactions"]) == 1


def test_report_reset_does_not_delete_official_demo_records(monkeypatch, tmp_path):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from app import database

    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "hissa-reset-test.db"))
    database.init_db()
    draft = {
        "member_id": "ramesh", "member_name": "Ramesh Kumar", "commodity": "rice",
        "quantity": 8, "location": "Surat",
        "transaction_date": datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat(),
        "source_text": "8 kilo rice", "language": "en",
    }
    database.save_reported_transaction(draft)
    database.reset_reported_transactions()
    state = database.get_state()
    assert len(state["reported_transactions"]) == 0
    assert len(state["official_transactions"]) == 2


def test_stale_demo_records_are_redated_so_comparison_still_works(monkeypatch, tmp_path):
    import sqlite3
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from app import database

    path = str(tmp_path / "hissa-stale.db")
    monkeypatch.setattr(database, "DB_PATH", path)
    database.init_db()
    with sqlite3.connect(path) as db:  # simulate a database created days ago
        db.execute("UPDATE official_transactions SET transaction_date='2026-01-01'")
    database.init_db()  # app restart

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    saved = database.save_reported_transaction({
        "member_id": "ramesh", "member_name": "Ramesh Kumar", "commodity": "rice", "quantity": 8,
        "location": "Surat", "transaction_date": today, "source_text": "x", "language": "en",
    })
    assert saved["status"] == "needs_verification" and saved["difference"] == 2
    assert len(database.get_state()["official_transactions"]) == 2


def test_multi_item_flow_saves_nothing_until_confirmed_then_saves_every_item(monkeypatch, tmp_path):
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient
    from app import database
    from app.main import app

    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "hissa-multi.db"))
    database.init_db()
    client = TestClient(app)

    drafted = client.post("/api/command", json={
        "transcript": "I collected 15 kgs of rice and 5 kgs of wheat today", "member_id": "sita", "language": "en",
    }).json()
    assert drafted["intent"] == "confirm_collection"
    assert drafted["state"]["reported_transactions"] == []
    assert database.get_state()["reported_transactions"] == []

    confirmed = client.post("/api/confirm", json={"draft": drafted["draft"]})
    assert confirmed.status_code == 200
    rows = {row["commodity"]: row for row in database.get_state()["reported_transactions"]}
    assert set(rows) == {"rice", "wheat"}
    assert rows["rice"]["quantity"] == 15 and rows["wheat"]["quantity"] == 5
    assert {row["member_id"] for row in rows.values()} == {"sita"}
    assert {row["location"] for row in rows.values()} == {"Ballia"}
    body = confirmed.json()["response"]
    assert "15" in body and "5" in body and "rice" in body and "wheat" in body


def test_invalid_item_rejects_the_whole_collection(monkeypatch, tmp_path):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from app import database

    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "hissa-atomic.db"))
    database.init_db()
    draft = {
        "member_id": "ramesh", "member_name": "Ramesh Kumar", "location": "Surat",
        "transaction_date": datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat(),
        "source_text": "test", "language": "en",
        "items": [{"commodity": "rice", "quantity": 8}, {"commodity": "wheat", "quantity": 500}],
    }
    with pytest.raises(ValueError):
        database.save_reported_collection(draft)
    assert database.get_state()["reported_transactions"] == []

