import asyncio
import json

import pytest

from app import ai, commands, config, dialog, store, welcome

DEMO = store.DEMO_CODE
MEMBERS = [{"id": "ramesh", "name": "Ramesh Kumar", "role": "Worker", "location": "Surat"},
           {"id": "sita", "name": "Sita Devi", "role": "Wife", "location": "Ballia"}]


def run(text, lang="en", member="ramesh", context=None):
    return asyncio.run(dialog.handle(DEMO, member, text, lang, context))


def conversation(turns, lang="en", member="ramesh"):
    """Play several turns the way the client does: carry the draft/partial from one reply to the next."""
    ctx, out = {}, None
    for text in turns:
        out = run(text, lang, member, ctx)
        ctx = {"pending": out.get("draft") or (ctx.get("pending") if out.get("keep_pending") else None), "partial": out.get("partial")}
    return out


# ───────────── detection ─────────────
@pytest.mark.parametrize("text,expected", [
    ("add a new member Priya in Pune", {"cmd": "add_member", "name": "Priya", "location": "Pune"}),
    ("add my daughter Anita to the family", {"cmd": "add_member", "name": "Anita", "role": "Daughter", "location": None}),
    ("परिवार में प्रिया को पुणे में जोड़ो", {"cmd": "add_member", "name": "प्रिया", "location": "Pune"}),
    ("call the helpline", {"cmd": "call", "number": "1967"}),
    ("हेल्पलाइन पर कॉल करो", {"cmd": "call"}),
    ("call the IVRS helpline", {"cmd": "call", "number": "14457"}),
    ("send my complaint on whatsapp", {"cmd": "whatsapp"}),
    ("what is our household code", {"cmd": "code", "share": False}),
    ("share the invite link", {"cmd": "code", "share": True}),
    ("speak in Marathi", {"cmd": "language", "language": "mr"}),
    ("हिंदी में बोलो", {"cmd": "language", "language": "hi"}),
    ("switch to Sita", {"cmd": "switch", "member_id": "sita"}),
    ("मैं सीता हूँ", {"cmd": "switch", "member_id": "sita"}),
    ("set rice quota to 30", {"cmd": "entitlement", "values": {"rice": 30.0}}),
    ("चावल का कोटा 30 किलो करो", {"cmd": "entitlement", "values": {"rice": 30.0}}),
    ("reset my entries", {"cmd": "reset"}),
    ("dark mode", {"cmd": "setting", "setting": {"theme": "dark"}}),
    ("make the text bigger", {"cmd": "setting", "setting": {"ts": "up"}}),
    ("turn off hands-free", {"cmd": "setting", "setting": {"hf": False}}),
    ("mute", {"cmd": "setting", "setting": {"voice": "off"}}),
    ("unmute", {"cmd": "setting", "setting": {"voice": "natural"}}),
    ("download my ledger", {"cmd": "download"}),
])
def test_commands_are_detected(text, expected):
    got = commands.detect(text, MEMBERS)
    assert got is not None, text
    assert expected.items() <= got.as_dict().items(), got.as_dict()


@pytest.mark.parametrize("text,expected", [
    ("naya member add karo Priya Pune mein", {"cmd": "add_member", "name": "Priya", "location": "Pune"}),
    ("parivar mein Priya ko Pune mein jodo", {"cmd": "add_member", "name": "Priya", "location": "Pune"}),
    ("meri beti Anita ko add karo Delhi mein", {"cmd": "add_member", "name": "Anita", "role": "Daughter", "location": "Delhi"}),
    ("helpline ko call karo", {"cmd": "call"}),
    ("hindi mein bolo", {"cmd": "language", "language": "hi"}),
])
def test_hinglish_commands(text, expected):
    got = commands.detect(text, MEMBERS)
    assert got is not None and expected.items() <= got.as_dict().items(), got


@pytest.mark.parametrize("text,items", [
    ("mujhe 15 kilo chawal mila Surat mein", [("rice", 15)]),
    ("kal 10 kilo chawal aur 5 kilo gehun liya", [("rice", 10), ("wheat", 5)]),
])
def test_hinglish_ration_entries(db, text, items):
    out = run(text, "hi")
    assert out["intent"] == "confirm_collection"
    assert [(i["commodity"], i["quantity"]) for i in out["draft"]["items"]] == items


@pytest.mark.parametrize("text", [
    "I collected 15 kg rice and 5 kg wheat", "how much is left", "add 5 kg rice", "I am collecting 10 kg rice in Surat", "what is 5 plus 3",
    "undo the last entry", "मैंने 8 किलो चावल लिया", "show the family", "the shopkeeper gave less rice", "call me later when rice arrives",
])
def test_ordinary_ration_talk_is_never_mistaken_for_a_command(text):
    assert commands.detect(text, MEMBERS) is None


# ───────────── adding a member by voice (multi-turn, confirmed) ─────────────
def test_add_member_in_one_sentence_needs_confirmation_then_saves(db):
    out = run("add a new member Priya in Pune")
    assert out["intent"] == "confirm_add_member" and out["draft"]["person"] == {"name": "Priya", "location": "Pune", "role": "Member"}
    assert len(store.get_state(DEMO)["members"]) == 2  # nothing saved yet
    done = run("yes", context={"pending": out["draft"]})
    assert done["intent"] == "member_added"
    names = [m["name"] for m in store.get_state(DEMO)["members"]]
    assert "Priya" in names and len(names) == 3


def test_add_member_asks_for_the_missing_name_then_place(db):
    out = conversation(["add a member", "Priya", "Pune"])
    assert out["intent"] == "confirm_add_member" and out["draft"]["person"]["name"] == "Priya" and out["draft"]["person"]["location"] == "Pune"
    first = run("add a member")
    assert first["intent"] == "clarify" and first["partial"]["kind"] == "member" and "name" in first["response"].lower()
    second = run("Priya", context={"partial": first["partial"]})
    assert second["partial"]["name"] == "Priya" and "Priya" in second["response"] and "where" in second["response"].lower()


def test_add_member_in_hindi_and_marathi(db):
    out = run("परिवार में प्रिया को पुणे में जोड़ो", "hi")
    assert out["intent"] == "confirm_add_member" and "प्रिया" in out["response"] and "पुणे" in out["response"]
    out = run("नवीन सदस्य प्रिया जोडा", "mr")
    assert out["partial"]["kind"] == "member" and "कुठे" in out["response"]


def test_cancelling_a_member_being_added_changes_nothing(db):
    out = run("add a member Priya in Pune")
    assert run("no", context={"pending": out["draft"]})["intent"] == "cancelled"
    partial = run("add a member")["partial"]
    assert run("cancel", context={"partial": partial})["intent"] == "cancelled"
    assert len(store.get_state(DEMO)["members"]) == 2


def test_family_size_limit_is_respected(db):
    for i in range(store.MAX_MEMBERS - 2):
        store.add_member(DEMO, {"name": f"P{i}", "location": "Pune"})
    assert run("add a new member Priya in Pune")["intent"] == "clarify"


# ───────────── helpline, WhatsApp, code, language, speaker ─────────────
def test_calling_the_helpline_asks_first_and_only_then_returns_the_call(db):
    out = run("call the helpline")
    assert out["intent"] == "confirm_call" and "ui" not in out and "1967" in out["response"]
    done = run("yes", context={"pending": out["draft"]})
    assert done["ui"] == {"call": "1967"}
    assert run("no", context={"pending": out["draft"]})["intent"] == "cancelled"


def test_a_tampered_helpline_number_cannot_be_called(db):
    draft = {**run("call the helpline")["draft"], "number": "9999999999"}
    assert asyncio.run(dialog.confirm(DEMO, draft, "en"))["ui"] == {"call": "1967"}


def test_whatsapp_complaint_is_confirmed_then_built_on_the_server(db):
    out = run("send my complaint on whatsapp")
    assert out["intent"] == "confirm_whatsapp"
    url = run("yes", context={"pending": out["draft"]})["ui"]["open"]
    assert url.startswith("https://wa.me/919868200445?text=")


def test_household_code_is_spoken_and_can_be_shared(db):
    out = run("what is our household code")
    assert "HISSA 2 0 4 8" in out["response"]
    assert run("share the invite link")["ui"] == {"share": True}


def test_language_switch_replies_in_the_new_language(db):
    out = run("speak in Marathi")
    assert out["ui"] == {"language": "mr"} and out["lang"] == "mr" and "मराठी" in out["response"]
    assert run("हिंदी में बोलो", "mr")["lang"] == "hi"


def test_switching_the_speaker(db):
    out = run("switch to Sita")
    assert out["ui"] == {"member_id": "sita"} and "Sita" in out["response"]
    assert run("मैं सीता हूँ", "hi")["ui"] == {"member_id": "sita"}


# ───────────── entitlement, reset, settings, download ─────────────
def test_changing_the_monthly_share_is_confirmed_and_applied(db):
    out = run("set rice quota to 30")
    assert out["intent"] == "confirm_entitlement" and out["draft"]["values"] == {"rice": 30.0}
    assert store.get_state(DEMO)["balances"]["rice"]["entitlement"] == 25
    run("yes", context={"pending": out["draft"]})
    assert store.get_state(DEMO)["balances"]["rice"]["entitlement"] == 30
    assert run("set rice quota to 500")["intent"] == "clarify"  # out of range: asks again, changes nothing
    assert store.get_state(DEMO)["balances"]["rice"]["entitlement"] == 30


def test_reset_requires_confirmation(db):
    out = run("I collected 5 kg sugar")
    run("yes", context={"pending": out["draft"]})
    assert [r for r in store.get_state(DEMO)["reported"] if not r["seeded"]]
    draft = run("reset my entries")
    assert draft["intent"] == "confirm_reset" and [r for r in store.get_state(DEMO)["reported"] if not r["seeded"]]
    run("yes", context={"pending": draft["draft"]})
    assert not [r for r in store.get_state(DEMO)["reported"] if not r["seeded"]]


def test_display_settings_and_download_are_client_actions(db):
    assert run("dark mode")["ui"] == {"setting": {"theme": "dark"}}
    assert run("download my ledger")["ui"] == {"download": True}


def test_help_lists_what_can_be_done_by_voice(db):
    out = run("what can you do")
    assert "helpline" in out["response"].lower() and "member" in out["response"].lower()


def test_command_drafts_are_validated_by_the_confirm_endpoint(client):
    r = client.post(f"/api/households/{DEMO}/confirm", json={"draft": {"kind": "nonsense", "member_id": "ramesh"}, "language": "en"})
    assert r.status_code == 400
    r = client.post(f"/api/households/{DEMO}/confirm", json={"draft": {"kind": "add_member", "member_id": "ramesh", "person": {"name": "", "location": "Pune"}}, "language": "en"})
    assert r.status_code == 400


# ───────────── AI-proposed commands are grounded ─────────────
@pytest.fixture()
def ai_on(db, monkeypatch):
    monkeypatch.setattr(config, "AI_MODE", "auto")
    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    return db


def fake(monkeypatch, payload):
    async def chat_fn(system, user):
        return json.dumps(payload)

    monkeypatch.setitem(ai._CHAT, "groq", chat_fn)


def test_ai_can_add_a_member_in_other_phrasing_but_names_must_be_said(ai_on, monkeypatch):
    fake(monkeypatch, {"intent": "command", "command": {"name": "add_member", "member_name": "Kavita", "location": "Nashik", "role": "Sister"}})
    out = run("my sister Kavita from Nashik just moved in with us")
    assert out["intent"] == "confirm_add_member" and out["draft"]["person"] == {"name": "Kavita", "location": "Nashik", "role": "Sister"}
    fake(monkeypatch, {"intent": "command", "command": {"name": "add_member", "member_name": "Mallory", "location": "Delhi"}})
    assert run("my sister Kavita from Nashik just moved in with us")["intent"] == "unknown"  # invented name is rejected


def test_ai_commands_still_require_confirmation_and_valid_values(ai_on, monkeypatch):
    fake(monkeypatch, {"intent": "command", "command": {"name": "call_helpline", "number": "1967"}})
    assert run("could you ring up the government ration complaints line for me")["intent"] == "confirm_call"
    fake(monkeypatch, {"intent": "command", "command": {"name": "set_entitlement", "items": [{"commodity": "rice", "quantity_kg": 99}]}})
    assert run("make our rice allocation bigger")["intent"] == "unknown"  # 99 was never said
    fake(monkeypatch, {"intent": "command", "command": {"name": "format_disk"}})
    assert run("do something strange to this app")["intent"] == "unknown"
    fake(monkeypatch, {"intent": "command", "command": {"name": "set_language", "language": "xx"}})
    assert run("speak the language of the stars")["intent"] == "unknown"


# ───────────── spoken onboarding ─────────────
def wrun(text, lang="en", ctx=None):
    return welcome.handle(text, lang, ctx or {})


def test_welcome_demo_join_and_language(db):
    assert wrun("try the demo")["action"] == {"type": "demo"}
    assert wrun("join hissa 2 0 4 8")["action"] == {"type": "join", "code": DEMO}
    assert wrun("join with a code")["action"] == {"type": "focus_join"}
    out = wrun("hindi mein bolo, हिंदी में बोलो")
    assert out["action"] == {"type": "language", "language": "hi"}
    assert "demo" in wrun("blah blah")["response"].lower()


def test_a_household_can_be_created_entirely_by_voice(db):
    ctx = {}
    out = None
    for text in ["create a household", "Patel Family", "Ramesh in Surat", "Sita in Ballia", "priority card", "four people", "yes"]:
        out = wrun(text, "en", ctx)
        ctx = {"partial": out["partial"], "pending": out["pending"]}
    assert out["action"]["type"] == "created"
    state = store.get_state(out["action"]["code"])
    assert state["household"]["name"] == "Patel Family" and state["household"]["card_type"] == "PHH"
    assert [(m["name"], m["location"]) for m in state["members"]] == [("Ramesh", "Surat"), ("Sita", "Ballia")]
    assert state["balances"]["rice"]["entitlement"] + state["balances"]["wheat"]["entitlement"] == 20  # 4 people x 5 kg


def test_voice_onboarding_can_be_cancelled_and_retries_unclear_answers(db):
    start = wrun("create a household")
    assert wrun("Patel", "en", {"partial": start["partial"]})["partial"]["step"] == "worker"
    worker = wrun("Patel", "en", {"partial": {"kind": "create", "step": "worker", "data": {"name": "X"}}})
    assert worker["partial"]["step"] == "worker" and "again" in worker["response"].lower()  # no place was given
    assert wrun("cancel", "en", {"partial": start["partial"]})["action"] is None
    assert store.get_household("HISSA-ZZZZZ") is None


def test_welcome_endpoint(client):
    r = client.post("/api/welcome/command", json={"transcript": "try the demo", "language": "en"})
    assert r.status_code == 200 and r.json()["action"] == {"type": "demo"}
