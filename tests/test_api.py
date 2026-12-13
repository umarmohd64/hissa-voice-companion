import pytest

from app import store

DEMO = store.DEMO_CODE


def say(client, text, member="ramesh", lang="en", context=None, code=DEMO):
    r = client.post(f"/api/households/{code}/command", json={"transcript": text, "member_id": member, "language": lang, "context": context})
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_config_need_no_keys(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["secrets_required"] is False and h["ai"]["nlu"] is False
    c = client.get("/api/config").json()
    assert len(c["languages"]) == 8 and c["demo_code"] == DEMO and c["capabilities"]["ai_nlu"] is False
    assert client.get("/").status_code == 200 and client.get("/static/js/app.js").status_code == 200


def test_multi_item_flow_saves_only_after_confirmation(client):
    d = say(client, "I collected 15 kgs of rice and 5 kgs of wheat today.", member="sita")
    assert d["intent"] == "confirm_collection" and d["draft"]["location"] == "Ballia"
    assert [(i["commodity"], i["quantity"]) for i in d["draft"]["items"]] == [("rice", 15), ("wheat", 5)]
    assert "15 kilograms of rice and 5 kilograms of wheat" in d["response"]
    assert not [r for r in client.get(f"/api/households/{DEMO}/state").json()["reported"] if not r["seeded"]]
    done = say(client, "yes", member="sita", context={"pending": d["draft"]})
    assert done["intent"] == "saved"
    mine = [r for r in done["state"]["reported"] if not r["seeded"]]
    assert {(r["commodity"], r["quantity"], r["member_id"], r["location"]) for r in mine} == {("rice", 15, "sita", "Ballia"), ("wheat", 5, "sita", "Ballia")}
    assert "rice" in done["response"] and "wheat" in done["response"]


def test_every_language_confirms_and_saves(client):
    for lang, member, text in [
        ("hi", "ramesh", "आज मैं 15 किलो चावल और 5 किलो गेहूं लिया"), ("mr", "sita", "आज मी 15 किलो तांदूळ आणि 5 किलो गहू घेतले"),
        ("bho", "ramesh", "आज हम 15 किलो चावल आ 5 किलो गेहूँ लेनी"), ("gu", "ramesh", "મેં 15 કિલો ચોખા અને 5 કિલો ઘઉં લીધા"),
        ("bn", "ramesh", "আজ আমি 15 কেজি চাল আর 5 কেজি গম নিয়েছি"), ("ta", "ramesh", "நான் 15 கிலோ அரிசியும் 5 கிலோ கோதுமையும் வாங்கினேன்"),
        ("te", "ramesh", "నేను 15 కిలోల బియ్యం 5 కిలోల గోధుమలు తీసుకున్నాను"),
    ]:
        client.post(f"/api/households/{DEMO}/reset")
        d = say(client, text, member=member, lang=lang)
        assert d["intent"] == "confirm_collection" and len(d["draft"]["items"]) == 2, lang
        assert d["lang"] == lang and "15" in d["response"] and "5" in d["response"]
        assert say(client, {"hi": "हाँ", "mr": "हो", "bho": "हाँ", "gu": "હા", "bn": "হ্যাঁ", "ta": "ஆம்", "te": "అవును"}[lang], member=member, lang=lang, context={"pending": d["draft"]})["intent"] == "saved"


def test_cancel_unclear_and_revision_never_save_the_wrong_thing(client):
    d = say(client, "I collected 15 kgs of rice and 5 kgs of wheat")
    assert say(client, "no", context={"pending": d["draft"]})["intent"] == "cancelled"
    assert say(client, "ठीक नहीं है", context={"pending": d["draft"]})["intent"] == "cancelled"
    unsure = say(client, "hmm let me think", context={"pending": d["draft"]})
    assert unsure["intent"] == "await_confirm" and unsure["keep_pending"] is True
    revised = say(client, "no, it was 6 kilos of rice", context={"pending": d["draft"]})
    assert revised["intent"] == "confirm_collection" and [(i["commodity"], i["quantity"]) for i in revised["draft"]["items"]] == [("rice", 6)]
    assert not [r for r in client.get(f"/api/households/{DEMO}/state").json()["reported"] if not r["seeded"]]


def test_clarification_remembers_what_was_already_said(client):
    first = say(client, "I got 8 kilos")
    assert first["intent"] == "clarify" and first["partial"]
    second = say(client, "rice", context={"partial": first["partial"]})
    assert second["intent"] == "confirm_collection" and second["draft"]["items"] == [{"commodity": "rice", "quantity": 8.0}]
    two = say(client, "I got rice and wheat")
    assert say(client, "10 and 5", context={"partial": two["partial"]})["draft"]["items"] == [{"commodity": "rice", "quantity": 10.0}, {"commodity": "wheat", "quantity": 5.0}]


def test_undo_and_correct_by_voice(client):
    d = say(client, "I collected 8 kilos of rice in Surat")
    saved = say(client, "yes", context={"pending": d["draft"]})
    fix = say(client, "actually it was 6 kg of rice")
    assert fix["intent"] == "confirm_correction" and fix["draft"]["replaces_batch"] == saved["saved"]["batch_id"]
    assert say(client, "yes", context={"pending": fix["draft"]})["intent"] == "saved"
    mine = [r for r in client.get(f"/api/households/{DEMO}/state").json()["reported"] if not r["seeded"]]
    assert [r["quantity"] for r in mine] == [6]
    undo = say(client, "undo the last entry")
    assert undo["intent"] == "confirm_undo"
    assert say(client, "yes", context={"pending": undo["draft"]})["intent"] == "undone"
    assert say(client, "undo the last entry")["response"].startswith("There is no recent entry")


def test_questions_answer_from_the_live_ledger(client):
    bal = say(client, "how much ration is left for us this month?")
    assert bal["intent"] == "balance" and "15 kilograms left in the official record" in bal["response"] and "15 kilograms of rice and 5 kilograms of wheat" in bal["response"]
    assert "20 kilograms left in the official record" not in bal["response"]
    assert "25 kilograms of rice and 10 kilograms of wheat" in say(client, "what is our monthly quota")["response"]
    assert say(client, "show recent entries")["intent"] == "history"
    assert say(client, "what is onorc")["intent"] == "faq"
    assert say(client, "open the family", lang="en")["ui"] == {"view": "family"}
    p = say(client, "the shopkeeper gave less ration")
    assert p["intent"] == "problem" and p["sheet"]["pack"]["category"] == "short" and "1967" in p["sheet"]["pack"]["text"]
    assert say(client, "qwerty zzz")["intent"] == "unknown"


def test_over_entitlement_warns_before_confirming(client):
    d = say(client, "I collected 30 kilos of rice")
    assert d["intent"] == "confirm_collection" and d["draft"]["warnings"][0]["id"] == "over" and d["response"].startswith("Note:")


def test_household_lifecycle_and_two_devices_see_each_other(client):
    r = client.post("/api/households", json={"name": "Test", "card_type": "AAY", "members": [{"name": "A", "location": "Surat", "language": "hi"}, {"name": "B", "location": "Patna"}]})
    assert r.status_code == 200
    code = r.json()["code"]
    assert client.post("/api/households/join", json={"code": code.lower()}).json()["code"] == code
    v0 = client.get(f"/api/households/{code}/version").json()["version"]
    d = say(client, "5 kg rice liya", member="m1", code=code, lang="hi")
    say(client, "हाँ", member="m1", code=code, lang="hi", context={"pending": d["draft"]})
    assert client.get(f"/api/households/{code}/version").json()["version"] > v0
    assert client.post(f"/api/households/{code}/members", json={"name": "C", "location": "Pune"}).json()["member"]["id"] == "m3"
    assert client.put(f"/api/households/{code}/entitlements", json={"sugar": 1}).status_code == 200
    assert client.post(f"/api/households/{code}/official", json={"commodity": "rice", "quantity": 5, "location": "Surat"}).status_code == 200
    assert client.get(f"/api/households/{code}/export.csv").text.startswith("type,date")
    assert client.get(f"/api/households/{code}/grievance?category=short").json()["category"] == "short"
    assert client.post(f"/api/households/{code}/reset").status_code == 200


@pytest.mark.parametrize("method,path,body,status", [
    ("post", "/api/households/join", {"code": "NOPE-1"}, 404),
    ("get", "/api/households/NOPE/state", None, 404),
    ("post", "/api/households/NOPE/command", {"transcript": "x", "member_id": "a"}, 404),
    ("post", f"/api/households/{DEMO}/command", {"transcript": "x", "member_id": "ghost"}, 400),
    ("post", f"/api/households/{DEMO}/command", {"transcript": "", "member_id": "ramesh"}, 422),
    ("post", f"/api/households/{DEMO}/command", {"transcript": "x" * 501, "member_id": "ramesh"}, 422),
    ("post", f"/api/households/{DEMO}/confirm", {"draft": {"kind": "collection", "member_id": "ramesh", "items": [{"commodity": "rice", "quantity": 500}], "location": "Surat", "transaction_date": "2026-01-01"}}, 400),
    ("post", f"/api/households/{DEMO}/confirm", {"draft": {}}, 400),
    ("post", f"/api/households/{DEMO}/undo", {"batch_id": "nothing"}, 400),
    ("post", "/api/households", {"name": "x", "members": []}, 422),
    ("put", f"/api/households/{DEMO}/entitlements", {"rice": -4}, 400),
    ("post", f"/api/households/{DEMO}/official", {"commodity": "rice", "quantity": 0, "location": "x"}, 400),
])
def test_bad_requests_get_clear_errors_not_crashes(client, method, path, body, status):
    r = getattr(client, method)(path, **({"json": body} if body is not None else {}))
    assert r.status_code == status, r.text
    assert "detail" in r.json()


def test_ai_endpoints_degrade_gracefully_without_keys(client):
    assert client.post("/api/stt", content=b"abc", headers={"content-type": "audio/webm"}).status_code == 503
    assert client.post("/api/tts", json={"text": "नमस्ते", "language": "hi"}).status_code == 503
