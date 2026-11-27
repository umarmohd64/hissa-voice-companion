from app.voice_engine import confirmation_intent, parse_voice_command


def test_hindi_collection_creates_confirmation_draft():
    result = parse_voice_command(
        "मैंने आज सूरत में 8 किलो चावल लिया है",
        language="hi",
        member_location="Surat",
        member_id="ramesh",
        member_name="Ramesh Kumar",
    )
    assert result.intent == "confirm_collection"
    assert result.draft["commodity"] == "rice"
    assert result.draft["quantity"] == 8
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
    assert result.draft["commodity"] == "wheat"
    assert result.draft["quantity"] == 5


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
