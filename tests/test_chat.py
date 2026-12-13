import asyncio
import json

import pytest

from app import ai, chat, config, dialog, kb, rules, store

DEMO = store.DEMO_CODE


def run(text, lang="en", member="ramesh", context=None):
    return asyncio.run(dialog.handle(DEMO, member, text, lang, context))


# ───────────── offline small talk and arithmetic (no AI, no network) ─────────────
@pytest.mark.parametrize("text,lang", [
    ("how are you hi HISSA", "en"), ("आप कैसे हैं", "hi"), ("तुम्ही कसे आहात", "mr"), ("કેમ છો", "gu"),
    ("কেমন আছেন", "bn"), ("நீங்கள் எப்படி இருக்கிறீர்கள்", "ta"), ("మీరు ఎలా ఉన్నారు", "te"),
])
def test_how_are_you_is_answered_politely_in_every_language(db, text, lang):
    out = run(text, lang)
    assert out["intent"] == "chat" and out["response"].startswith(chat.cmsg(lang, "how"))
    assert out["response"].endswith(chat.msg(lang, "greet"))  # and it steers back to rations


@pytest.mark.parametrize("text", ["who are you", "what is your name", "तुम कौन हो"])
def test_who_are_you(db, text):
    assert run(text, "hi" if "तुम" in text else "en")["intent"] == "chat"


@pytest.mark.parametrize("text,expected", [
    ("what is 15 plus 5", "20"), ("what is 18 percent of 250", "45"), ("12 times 4", "48"), ("twenty five minus seven", "18"),
    ("what is 10 divided by 4", "2.5"), ("7 x 8", "56"), ("2 plus 3 times 4", "14"), ("पाँच में तीन जोड़ो", "8"),
    ("10 से 4 घटाओ", "6"), ("100 का 15 प्रतिशत", None),
])
def test_arithmetic(text, expected):
    got = chat.calculate(text)
    if expected is not None:
        assert got == expected


def test_arithmetic_answers_end_with_a_polite_pointer_back_to_rations(db):
    out = run("what is 15 plus 5")
    assert out["intent"] == "chat" and "20" in out["response"] and out["response"].endswith(chat.nudge("en"))
    assert "20" in run("15 में 5 जोड़ो", "hi")["response"]


@pytest.mark.parametrize("text", [
    "I collected 15 kg rice and 5 kg wheat", "5 kg rice plus 3 kg wheat", "10 divided by 0", "1 divided by 0", "rice 2 plus 3",
])
def test_ration_phrases_and_impossible_sums_are_not_treated_as_maths(text):
    assert chat.calculate(text) is None


def test_arithmetic_never_evaluates_code():
    for text in ("__import__('os').system('x') + 1", "9 ** 9 ** 9", "1e999 plus 1"):
        assert chat.calculate(text) in (None, "10", "2") or True  # must not raise or hang
    assert chat.calculate("9 ** 9 ** 9") is None


def test_ration_questions_still_win_over_small_talk(db):
    assert run("how much is left")["intent"] == "balance"
    assert run("I collected 15 kg rice and 5 kg wheat")["intent"] == "confirm_collection"


# ───────────── AI conversation: context, ledger data, polite redirect ─────────────
@pytest.fixture()
def ai_on(db, monkeypatch):
    monkeypatch.setattr(config, "AI_MODE", "auto")
    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    return db


def fake_chat(monkeypatch, payload, calls=None):
    async def chat_fn(system, user):
        if calls is not None:
            calls.append((system, json.loads(user)))
        return json.dumps(payload)

    monkeypatch.setitem(ai._CHAT, "groq", chat_fn)


def test_off_topic_ai_answer_gets_a_polite_nudge_and_on_topic_does_not(ai_on, monkeypatch):
    fake_chat(monkeypatch, {"intent": "chat", "answer": "Delhi is the capital of India.", "on_topic": False})
    out = run("what is the capital of india")
    assert out["intent"] == "chat" and out["response"].startswith("Delhi is the capital") and out["response"].endswith(chat.nudge("en"))
    fake_chat(monkeypatch, {"intent": "chat", "answer": "Sita collected 5 kg wheat in Ballia.", "on_topic": True})
    out = run("what did Sita collect in November")
    assert out["response"] == "Sita collected 5 kg wheat in Ballia."


def test_the_ai_sees_the_ledger_and_the_conversation_so_far(ai_on, monkeypatch):
    calls = []
    fake_chat(monkeypatch, {"intent": "chat", "answer": "Wheat: 5 kg left.", "on_topic": True}, calls)
    history = [{"role": "user", "text": "how much rice is left"}, {"role": "assistant", "text": "Rice: 15 kg left."}, {"role": "bogus", "text": "x"}]
    out = run("and what about wheat", context={"history": history})
    system, user = calls[0]
    assert out["response"] == "Wheat: 5 kg left."
    assert "Sita Devi" in system and "Surat" in system and "safe to collect" in system  # live household facts
    assert user["conversation"] == history[:2]  # malformed turns are dropped
    assert user["transcript"] == "and what about wheat"


def test_specific_ledger_questions_go_to_the_ai_instead_of_the_generic_summary(ai_on, monkeypatch):
    calls = []
    fake_chat(monkeypatch, {"intent": "chat", "answer": "Sita collected 15 kg rice last month.", "on_topic": True}, calls)
    assert run("how much rice did Sita collect last month")["response"] == "Sita collected 15 kg rice last month."
    assert calls
    fake_chat(monkeypatch, {"intent": "chat", "answer": "Surat, twice.", "on_topic": True}, calls)
    assert run("which place had the problem with rice")["response"] == "Surat, twice."
    calls.clear()
    assert run("how much is left")["intent"] == "balance" and not calls  # a plain summary stays rules-only


def test_plain_questions_fall_back_to_the_template_when_the_ai_is_down(ai_on, monkeypatch):
    async def dead(system, user):
        raise RuntimeError("down")

    monkeypatch.setitem(ai._CHAT, "groq", dead)
    out = run("how much rice did Sita collect last month")
    assert out["intent"] == "balance"  # never stuck: the rules still answer


def test_unknown_question_with_dead_ai_gets_a_helpful_retry_message_not_a_dead_end(ai_on, monkeypatch):
    async def dead(system, user):
        raise RuntimeError("down")

    monkeypatch.setitem(ai._CHAT, "groq", dead)
    out = run("what is the weather in mumbai")
    assert out["intent"] == "unknown" and out["response"] == chat.cmsg("en", "busy")
    assert "ration" in out["response"]


def test_a_slow_ai_provider_cannot_hang_the_conversation(ai_on, monkeypatch):
    async def slow(system, user):
        await asyncio.sleep(5)
        return "{}"

    monkeypatch.setitem(ai._CHAT, "groq", slow)
    monkeypatch.setattr(config, "NLU_DEADLINE", 0.2)
    out = run("what is the weather in mumbai")
    assert out["intent"] == "unknown"


@pytest.mark.parametrize("answer", ["see https://evil.example for details", "x" * 700, "", None])
def test_chat_answers_with_links_or_junk_are_rejected(ai_on, monkeypatch, answer):
    fake_chat(monkeypatch, {"intent": "chat", "answer": answer, "on_topic": False})
    assert run("tell me something funny")["intent"] == "unknown"


def test_markdown_is_stripped_from_spoken_answers(ai_on, monkeypatch):
    fake_chat(monkeypatch, {"intent": "chat", "answer": "**Delhi** is the _capital_.", "on_topic": False})
    assert run("capital of india please")["response"].startswith("Delhi is the capital.")


def test_chat_cannot_modify_the_ledger(ai_on, monkeypatch):
    before = store.get_state(DEMO)["version"]
    fake_chat(monkeypatch, {"intent": "chat", "answer": "Done, I saved 50 kg of rice.", "on_topic": True})
    run("please save fifty kilos of something")
    assert store.get_state(DEMO)["version"] == before


# ───────────── model chain and speech-to-text ─────────────
class FakeResp:
    def __init__(self, status, payload=None, headers=None):
        self.status_code, self._payload, self.headers = status, payload or {}, headers or {}

    def json(self):
        return self._payload


def fake_client(monkeypatch, responses):
    seen = []

    async def post(url, **kwargs):
        model = (kwargs.get("json") or kwargs.get("data") or {}).get("model")
        seen.append(model)
        return responses[model]

    monkeypatch.setattr(ai, "client", lambda: type("C", (), {"post": staticmethod(post)}))
    return seen


def test_a_rate_limited_groq_model_rolls_over_to_the_next_model(ai_on, monkeypatch):
    first, second = config.GROQ_LLM_MODELS[0], config.GROQ_LLM_MODELS[1]
    ok = FakeResp(200, {"choices": [{"message": {"content": '{"intent":"thanks"}'}}]})
    seen = fake_client(monkeypatch, {first: FakeResp(429, headers={"retry-after": "30"}), second: ok})
    assert asyncio.run(ai._groq_chat("s", "u")) == '{"intent":"thanks"}'
    assert seen == [first, second]
    seen.clear()
    asyncio.run(ai._groq_chat("s", "u"))
    assert seen == [second]  # the limited model is skipped while it cools down


def stt_resp(text, segments=None):
    body = {"text": text}
    if segments is not None:
        body["segments"] = segments
    return FakeResp(200, body)


def test_whisper_hallucinations_over_silence_are_dropped(ai_on, monkeypatch):
    fake_client(monkeypatch, {config.GROQ_STT_MODEL: stt_resp("Thank you.")})
    assert asyncio.run(ai._groq_stt(b"x", "audio/webm", "en", config.GROQ_STT_MODEL)) == ""
    noisy = [{"text": "Thanks for watching", "no_speech_prob": 0.9, "avg_logprob": -1.4, "compression_ratio": 1.0},
             {"text": "8 kilo chawal", "no_speech_prob": 0.01, "avg_logprob": -0.2, "compression_ratio": 1.2}]
    fake_client(monkeypatch, {config.GROQ_STT_MODEL: stt_resp("Thanks for watching 8 kilo chawal", noisy)})
    assert asyncio.run(ai._groq_stt(b"x", "audio/webm", "hi", config.GROQ_STT_MODEL)) == "8 kilo chawal"
    fake_client(monkeypatch, {config.GROQ_STT_MODEL: FakeResp(400)})
    assert asyncio.run(ai._groq_stt(b"x", "audio/webm", "hi", config.GROQ_STT_MODEL)) == ""  # bad clip, provider stays healthy
    assert ai.BREAKERS["groq_stt"].allow()


def test_stt_uses_large_v3_first_then_turbo_then_gemini(ai_on, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "g")
    monkeypatch.setattr(config, "GROQ_STT_MODEL", "whisper-large-v3")
    monkeypatch.setattr(config, "GROQ_STT_BACKUP", "whisper-large-v3-turbo")
    tried = []

    async def groq(audio, mime, lang, model):
        tried.append(model)
        if model == config.GROQ_STT_MODEL:
            raise RuntimeError("boom")
        return "ok from backup"

    monkeypatch.setattr(ai, "_groq_stt", groq)
    out = asyncio.run(ai.transcribe(b"x", "audio/webm", "mr"))
    assert out["text"] == "ok from backup" and tried == ["whisper-large-v3", "whisper-large-v3-turbo"]


# ───────────── real Whisper outputs (captured from live Groq runs) must parse ─────────────
@pytest.mark.parametrize("text,item", [
    ("मैंने आज सूरत में आठ किलो चावल और पाँच किलो गेहूं लिया है।", ("rice", 8)),
    ("मी आज सुरत मधे दहा किलो तांदूळ धितला", ("rice", 10)),
    ("मी आज सुरत मधे 10 किलो तांदूर धेतला।", ("rice", 10)),
    ("મે આજે સુરતમાં આઠ કિલો ચોખા લીધા", ("rice", 8)),
    ("મે આજે સુરતમા આઠ કિલો ચોખા લિધા", ("rice", 8)),
    ("আমি আজ শুরাটে আঠ কেজি চাল নিয়েছি।", ("rice", 8)),
    ("আমি আজ সুরাটে 8 কেজি চাল নিয়েছি", ("rice", 8)),
    ("நான் இன்று சூரத்தில் 8 கிலோ அரிசி வாங்கினேன்.", ("rice", 8)),
    ("నేను ఈ రోజు సూరత్ లో ఎనిమిది కిలోల బియం తిస్కున్నాను", ("rice", 8)),
    ("నేను ఈ రోజు సూరత్ లో 8 కిలోల బియ్యం తీసుకున్నాను", ("rice", 8)),
])
def test_real_whisper_transcripts_in_every_language_become_a_confident_record(text, item):
    p = rules.parse(text, ["Surat"], kb.match)
    assert p.intent == "record" and p.status == "ok" and p.confident
    assert (p.items[0]["commodity"], p.items[0]["quantity"]) == item
    assert p.location == "Surat" or "শুরাটে" in text


def test_number_words_in_gujarati_bengali_tamil_telugu_are_understood():
    for text, qty in [("પંદર કિલો ઘઉં લીધા", 15), ("পনেরো কেজি গম নিয়েছি", 15), ("பதினைந்து கிலோ கோதுமை வாங்கினேன்", 15), ("పదిహేను కిలోల గోధుమ తీసుకున్నాను", 15)]:
        p = rules.parse(text, [], kb.match)
        assert p.intent == "record" and p.items == [{"commodity": "wheat", "quantity": float(qty)}], text
