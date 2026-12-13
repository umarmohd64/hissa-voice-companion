"""Spoken onboarding: start the demo, join with a code, or create a household, all by voice.

The welcome screen has no household yet, so this works without one. State travels with the client: `partial`
holds the question being answered, `pending` holds the household waiting for a yes. Nothing is created until the
family confirms.
"""

from __future__ import annotations

import re
from typing import Optional

from . import chat, commands, rules, store
from .langs import LANGS, lang_of

DEMO_CUES = [
    "demo", "try", "trial", "sample", "डेमो", "आज़मा", "आजमा", "ट्राई", "डेमो वापर", "અજમાવ", "ડેમો", "ডেমো", "டெமோ", "డెమో",
]
CREATE_CUES = [
    "create", "new household", "new family", "make a household", "make a family", "start a household", "set up", "setup", "register", "नया परिवार", "परिवार बना",
    "बनाओ", "बनाना", "बनाइए", "नवीन कुटुंब", "कुटुंब तयार", "कुटुंब बनवा", "तयार करा", "નવો પરિવાર", "પરિવાર બનાવ", "নতুন পরিবার", "পরিবার তৈরি",
    "குடும்பத்தை உருவாக்கு", "புதிய குடும்பம்", "కుటుంబాన్ని సృష్టించు", "కొత్త కుటుంబం",
]
JOIN_CUES = ["join", "जॉइन", "जुड़", "सामील", "જોડાઓ", "যোগ দাও", "இணை", "చేరు"]
SKIP_CUES = ["skip", "none", "no one", "nobody", "nothing", "छोड़ो", "छोड़", "कोई नहीं", "कोई भी नहीं", "सोडा", "कोणी नाही", "છોડો", "કોઈ નથી", "বাদ দাও", "কেউ না", "தவிர்", "யாரும் இல்லை", "వదిలేయి", "ఎవరూ లేరు"]
AAY_CUES = ["antyodaya", "aay", "अंत्योदय", "अन्त्योदय", "अंतोदय", "અંત્યોદય", "অন্ত্যোদয়", "அந்தியோதயா", "అంత్యోదయ", "yellow", "35"]
PHH_CUES = ["priority", "phh", "pink", "प्राथमिकता", "प्राधान्य", "પ્રાથમિકતા", "অগ্রাধিকার", "முன்னுரிமை", "ప్రాధాన్యత"]


def _out(lang: str, response: str, **extra) -> dict:
    return {"response": response, "lang": lang, "partial": None, "pending": None, "action": None, **extra}


HOUSEHOLD_FILLER = set("call it name is the our my a an of we us please let say should be नाम है रखो रखें रखिए का हमारा हमारी कृपया नाव आहे ठेवा माझा आमचे".split())


def _household_name(text: str) -> Optional[str]:
    toks = [t for t in rules.tokens(rules.normalise(text)) if t not in HOUSEHOLD_FILLER and not any(c.isdigit() for c in t)][:4]
    name = " ".join(toks).strip()
    if not name:
        return None
    return name.title() if name.isascii() else name


def _spoken_code(norm: str) -> Optional[str]:
    norm = chat._words_to_digits(norm.replace("हिस्सा", "hissa"))
    m = re.search(r"hissa[\s\-]*([a-z0-9\s\-]{3,24})", norm)
    if not m:
        return None
    chars = re.sub(r"[^a-z0-9]", "", m.group(1)).upper()
    for length in (5, 4):
        if len(chars) >= length and store.get_household(f"HISSA-{chars[:length]}"):
            return f"HISSA-{chars[:length]}"
    return None


def _create(pending: dict, lang: str) -> dict:
    data = pending["household"]
    code = store.create_household({**data, "simulate": True})
    return _out(lang, commands.cmsg(lang, "w_created", name=data["name"], code=commands.spoken_code(code)),
                action={"type": "created", "code": code, "member_id": "m1"})


def _draft(data: dict, lang: str) -> dict:
    members = [{"name": data["worker"][0], "location": data["worker"][1], "role": "Worker", "language": lang, "is_home": False}]
    if data.get("home"):
        members.append({"name": data["home"][0], "location": data["home"][1], "role": "Family", "language": lang, "is_home": True})
    household = {"name": data["name"], "home_state": "India", "card_type": data["card"], "persons": data.get("persons", 4), "members": members}
    return _out(lang, commands.cmsg(lang, "w_draft", name=data["name"], count=len(members)), pending={"kind": "create", "household": household})


def _step(partial: dict, text: str, lang: str) -> dict:
    step, data = partial["step"], dict(partial.get("data") or {})
    norm = rules.normalise(text)
    retry = {"kind": "create", "step": step, "data": data}
    if step == "name":
        name = _household_name(text)
        if not name:
            return _out(lang, commands.cmsg(lang, "w_retry") + " " + commands.cmsg(lang, "w_ask_name"), partial=retry)
        data["name"] = name
        return _out(lang, commands.cmsg(lang, "w_ask_worker"), partial={"kind": "create", "step": "worker", "data": data})
    if step == "worker":
        who, place = commands.name_and_place(text)
        if not who or not place:
            return _out(lang, commands.cmsg(lang, "w_retry") + " " + commands.cmsg(lang, "w_ask_worker"), partial=retry)
        data["worker"] = [who, place]
        return _out(lang, commands.cmsg(lang, "w_ask_home"), partial={"kind": "create", "step": "home", "data": data})
    if step == "home":
        if rules.has_any(norm, SKIP_CUES):
            data["home"] = None
        else:
            who, place = commands.name_and_place(text)
            if not who or not place:
                return _out(lang, commands.cmsg(lang, "w_retry") + " " + commands.cmsg(lang, "w_ask_home"), partial=retry)
            data["home"] = [who, place]
        return _out(lang, commands.cmsg(lang, "w_ask_card"), partial={"kind": "create", "step": "card", "data": data})
    if step == "card":
        if rules.has_any(norm, AAY_CUES):
            data["card"], data["persons"] = "AAY", 4
            return _draft(data, lang)
        if rules.has_any(norm, PHH_CUES):
            data["card"] = "PHH"
            return _out(lang, commands.cmsg(lang, "w_ask_persons"), partial={"kind": "create", "step": "persons", "data": data})
        return _out(lang, commands.cmsg(lang, "w_retry") + " " + commands.cmsg(lang, "w_ask_card"), partial=retry)
    nums = [int(n) for n in rules.said_numbers(chat._words_to_digits(norm)) if float(n).is_integer() and 1 <= n <= 20]
    if not nums:
        return _out(lang, commands.cmsg(lang, "w_retry") + " " + commands.cmsg(lang, "w_ask_persons"), partial=retry)
    data["persons"] = nums[0]
    return _draft(data, lang)


def handle(transcript: str, language: str, context: Optional[dict] = None) -> dict:
    lang = lang_of(language)
    text = " ".join((transcript or "").split())[:300]
    ctx = context or {}
    norm = rules.normalise(text)
    pending = ctx.get("pending") if isinstance(ctx.get("pending"), dict) else None
    partial = ctx.get("partial") if isinstance(ctx.get("partial"), dict) else None

    if pending and pending.get("kind") == "create" and isinstance(pending.get("household"), dict):
        decision = rules.yes_no(text)
        if decision is True:
            return _create(pending, lang)
        if decision is False:
            return _out(lang, commands.cmsg(lang, "cancelled"))
        return _out(lang, commands.cmsg(lang, "w_draft", name=pending["household"]["name"], count=len(pending["household"]["members"])), pending=pending)
    if partial and partial.get("kind") == "create" and partial.get("step") in ("name", "worker", "home", "card", "persons"):
        if commands.wants_cancel(text):
            return _out(lang, commands.cmsg(lang, "cancelled"))
        return _step(partial, text, lang)

    code = _spoken_code(norm)
    if code:
        return _out(lang, commands.cmsg(lang, "w_demo") if code == store.DEMO_CODE else commands.cmsg(lang, "ui_done"), action={"type": "join", "code": code})
    cmd = commands.detect(text, [])
    if cmd and cmd.name == "language":
        target = cmd.data["language"]
        return _out(target, commands.cmsg(target, "lang_set", language=LANGS[target]["native"]), action={"type": "language", "language": target})
    if rules.has_any(norm, CREATE_CUES):
        return _out(lang, commands.cmsg(lang, "w_ask_name"), partial={"kind": "create", "step": "name", "data": {}})
    if rules.has_any(norm, DEMO_CUES):
        return _out(lang, commands.cmsg(lang, "w_demo"), action={"type": "demo"})
    if rules.has_any(norm, JOIN_CUES):
        return _out(lang, commands.cmsg(lang, "w_join_ask"), action={"type": "focus_join"})
    quick = chat.offline_reply(text, lang)
    if quick is not None:
        return _out(lang, quick[1])
    return _out(lang, commands.cmsg(lang, "w_help"))


def _native(code: str) -> str:
    from .langs import LANGS

    return LANGS[code]["native"]
