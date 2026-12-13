"""Conversation logic: turns one utterance into a reply, a draft to confirm, or a saved/undone entry.

Rules handle everything involving numbers. The optional LLM only helps when the rules do not understand,
and nothing is saved until the family says yes.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Optional
from urllib.parse import quote

from . import ai, chat, commands, kb, rules, store
from .langs import (
    COMMODITIES, LANGS, describe_items, grain_label, join_phrases, lang_of, member_label, msg, num, place_label, view_label,
)
from .rules import Parsed, canonical_place

# Detail questions the fixed balance/history templates would answer too broadly ("how much did Sita collect?").
DETAIL_CUES = ["why", "compare", "total", "difference", "most", "least", "more than", "less than", "who ", "which", "when did",
               "क्यों", "कब", "किसने", "कितना लिया", "तुलना", "कुल"]


def _data_snapshot(state: dict) -> str:
    """A compact, factual summary of the household for the AI. It may only answer household questions from this."""
    hh, period = state["household"], state["period"]
    names = {m["id"]: m["name"] for m in state["members"]}
    lines = [
        f"Household: {hh['name']}, card {hh['card_type']}, home state {hh['home_state']}. Month {period['month']}, {period['days_left']} days left.",
        "Members: " + "; ".join(f"{m['name']} ({m['role']}, in {m['location']})" for m in state["members"]),
        "This month per grain (kg): " + "; ".join(
            f"{c} entitled {b['entitlement']:g}, shop issued {b['official_issued']:g}, family reported {b['family_reported']:g}, safe to collect {b['safe_to_collect']:g}"
            for c, b in state["balances"].items() if b["entitlement"] > 0),
    ]
    rows = sorted(state["reported"], key=lambda r: (r["transaction_date"], r["id"]), reverse=True)[:9]
    if rows:
        lines.append("Family reports, newest first: " + "; ".join(
            f"{r['transaction_date']} {names.get(r['member_id'], r['member_name'])} {r['commodity']} {r['quantity']:g} kg at {r['location']} ({r['match']['status']}"
            + (f", shop {r['match']['official_quantity']:g}" if r["match"]["status"] == "differs" else "") + ")" for r in rows))
    shop = sorted(state["official"], key=lambda r: (r["transaction_date"], r["id"]), reverse=True)[:6]
    if shop:
        lines.append("Shop (ePoS) records, newest first: " + "; ".join(f"{r['transaction_date']} {r['commodity']} {r['quantity']:g} kg at {r['location']}" for r in shop))
    for ins in state.get("insights", []):
        if ins.get("id") == "pattern":
            lines.append(f"Pattern: at {ins['location']} the shop recorded less {ins['commodity']} than reported in {ins['count']} of {ins['checked']} checks, about {ins['avg']:g} kg each time.")
    lines.append("Simulated data, not connected to any government system.")
    return "\n".join(lines)[:3200]


def _warn_text(lang: str, warnings: list[dict]) -> str:
    parts = []
    for w in warnings:
        if w["id"] == "over":
            parts.append(msg(lang, "over_warn", over=num(w["over"])))
        elif w["id"] == "duplicate":
            parts.append(msg(lang, "dup_warn"))
    return " ".join(parts) + (" " if parts else "")


def _when_text(lang: str, offset: int, when) -> str:
    if offset == 0:
        return ""
    if offset == -1:
        return msg(lang, "when_yesterday")
    if offset == -2:
        return msg(lang, "when_before")
    return msg(lang, "when_date", date=when.isoformat())


def _balance_reply(lang: str, state: dict) -> str:
    lines = [msg(lang, "bal_intro", days=state["period"]["days_left"])]
    safe = []
    for c, b in state["balances"].items():
        if b["entitlement"] <= 0:
            continue
        lines.append(msg(lang, "bal_line", grain=grain_label(lang, c).capitalize(), official=num(b["official_remaining"]), family=num(b["family_remaining"])))
        if b["safe_to_collect"] > 0:
            safe.append({"commodity": c, "quantity": b["safe_to_collect"]})
    lines.append(msg(lang, "safe_line", items=describe_items(lang, safe)) if safe else msg(lang, "safe_none"))
    lines.append(msg(lang, "bal_note"))
    return " ".join(lines)


def _history_reply(lang: str, state: dict) -> str:
    recent = [r for r in state["reported"]][:3]
    if not recent:
        return msg(lang, "hist_empty")
    lines = [msg(lang, "hist_intro")]
    for r in recent:
        lines.append(msg(lang, "hist_line", items=describe_items(lang, [r]), who=member_label(lang, r["member_id"], r["member_name"]),
                         place=place_label(lang, r["location"]), date=r["transaction_date"]))
    return " ".join(lines)


def _saved_reply(lang: str, result: dict, corrected: bool) -> str:
    items = [{"commodity": r["commodity"], "quantity": r["quantity"]} for r in result["items"]]
    sentences = [msg(lang, "fixed" if corrected else "saved", items=describe_items(lang, items))]
    advice = False
    for row in result["items"]:
        grain, m = grain_label(lang, row["commodity"]).capitalize(), row["match"]
        if m["status"] == "differs":
            advice = True
            sentences.append(msg(lang, "cmp_diff", grain=grain, official=num(m["official_quantity"]), reported=num(row["quantity"]), diff=num(abs(m["difference"]))))
        elif m["status"] == "matched":
            sentences.append(msg(lang, "cmp_match", grain=grain))
        else:
            sentences.append(msg(lang, "cmp_none", grain=grain))
    if advice:
        sentences.append(msg(lang, "cmp_advice"))
    return " ".join(sentences)


def _result(state: dict, intent: str, response: str, lang: str, **extra) -> dict:
    return {"intent": intent, "response": response, "lang": lang, "state": state, "ai": extra.pop("ai", {"used": False}), **extra}


# ───────────────────────────── voice commands for the whole app ─────────────────────────────
PENDING_KINDS = ("collection", "undo", "correction", "add_member", "entitlement", "reset", "call", "whatsapp")
CMD_KINDS = ("add_member", "entitlement", "reset", "call", "whatsapp")
HELPLINES = ("1967", "14457")
WHATSAPP_NUMBER = "919868200445"


def _cmd_draft(state: dict, member: dict, kind: str, lang: str, summary: str, **extra) -> dict:
    draft = {"kind": kind, "member_id": member["id"], "member_name": member["name"], "summary": summary, **extra}
    return _result(state, f"confirm_{kind}", summary, lang, draft=draft)


def _member_next(state: dict, member: dict, data: dict, lang: str) -> dict:
    """Ask for whichever detail of the new member is still missing, or show the confirmation."""
    if len(state["members"]) >= store.MAX_MEMBERS:
        return _result(state, "clarify", commands.cmsg(lang, "full", n=store.MAX_MEMBERS), lang)
    partial = {"kind": "member", "name": data.get("name"), "location": data.get("location"), "role": data.get("role") or "Member"}
    if not partial["name"]:
        return _result(state, "clarify", commands.cmsg(lang, "ask_name"), lang, partial=partial)
    if not partial["location"]:
        return _result(state, "clarify", commands.cmsg(lang, "ask_place", name=partial["name"]), lang, partial=partial)
    summary = commands.cmsg(lang, "draft_add", name=partial["name"], place=place_label(lang, partial["location"]))
    return _cmd_draft(state, member, "add_member", lang, summary, person={"name": partial["name"], "location": partial["location"], "role": partial["role"]})


def _member_slot(state: dict, member: dict, partial: dict, text: str, lang: str) -> dict:
    """Fill the next missing detail of a member being added by voice."""
    if commands.wants_cancel(text) or rules.yes_no(text) is False:
        return _result(state, "cancelled", commands.cmsg(lang, "cancelled"), lang)
    data = dict(partial)
    if not data.get("name"):
        name, place = commands.name_and_place(text)
        data["name"] = name or commands.answer_name(text)
        if place and not data.get("location"):
            data["location"] = place
    elif not data.get("location"):
        data["location"] = commands.answer_place(text)
    return _member_next(state, member, data, lang)


def _find_target(state: dict, cmd: dict, text: str) -> Optional[dict]:
    if cmd.get("member_id"):
        return next((m for m in state["members"] if m["id"] == cmd["member_id"]), None)
    return commands.find_member(cmd.get("member_name") or text, state["members"])


def _run_command(code: str, member: dict, state: dict, cmd: dict, lang: str, text: str) -> dict:
    name = cmd["cmd"]
    if name == "add_member":
        return _member_next(state, member, cmd, lang)
    if name == "switch":
        target = _find_target(state, cmd, text)
        if target is None:
            return _result(state, "clarify", commands.cmsg(lang, "no_member", name=cmd.get("member_name") or ""), lang)
        return _result(state, "switched", commands.cmsg(lang, "switched", name=member_label(lang, target["id"], target["name"])), lang, ui={"member_id": target["id"]})
    if name == "language":
        target = cmd["language"] if cmd.get("language") in LANGS else lang
        return _result(state, "language", commands.cmsg(target, "lang_set", language=LANGS[target]["native"]), target, ui={"language": target})
    if name == "call":
        number = cmd.get("number") if cmd.get("number") in HELPLINES else "1967"
        return _cmd_draft(state, member, "call", lang, commands.cmsg(lang, "draft_call", number=number), number=number)
    if name == "whatsapp":
        return _cmd_draft(state, member, "whatsapp", lang, commands.cmsg(lang, "draft_wa"))
    if name == "code":
        text_out = commands.cmsg(lang, "share_open" if cmd.get("share") else "code_is", code=commands.spoken_code(state["household"]["code"]))
        return _result(state, "code", text_out, lang, ui={"share": True} if cmd.get("share") else {"toast": state["household"]["code"]})
    if name == "entitlement":
        values = {c: q for c, q in (cmd.get("values") or {}).items() if c in COMMODITIES and 0 <= q <= 200}
        if not values:
            return _result(state, "clarify", commands.cmsg(lang, "ent_bad"), lang)
        items = describe_items(lang, [{"commodity": c, "quantity": q} for c, q in values.items()])
        return _cmd_draft(state, member, "entitlement", lang, commands.cmsg(lang, "draft_ent", items=items), values=values)
    if name == "reset":
        return _cmd_draft(state, member, "reset", lang, commands.cmsg(lang, "draft_reset"))
    if name == "setting":
        return _result(state, "setting", commands.cmsg(lang, "ui_done"), lang, ui={"setting": cmd.get("setting") or {}})
    if name == "download":
        return _result(state, "download", commands.cmsg(lang, "download"), lang, ui={"download": True})
    return _result(state, "unknown", msg(lang, "unknown"), lang)


async def _confirm_command(code: str, member: dict, pending: dict, lang: str) -> dict:
    kind = pending["kind"]
    if kind == "add_member":
        data = pending.get("person") or {}
        current = store.get_state(code)
        if len(current["members"]) >= store.MAX_MEMBERS:
            return _result(current, "clarify", commands.cmsg(lang, "full", n=store.MAX_MEMBERS), lang)
        new = store.add_member(code, {"name": data.get("name"), "role": data.get("role") or "Member", "location": data.get("location"), "language": lang, "is_home": False})
        return _result(store.get_state(code), "member_added", commands.cmsg(lang, "added", name=new["name"]), lang, added=new)
    if kind == "entitlement":
        values = {c: q for c, q in (pending.get("values") or {}).items() if c in COMMODITIES}
        store.set_entitlements(code, values)
        items = describe_items(lang, [{"commodity": c, "quantity": float(q)} for c, q in values.items()])
        return _result(store.get_state(code), "entitlement_set", commands.cmsg(lang, "ent_done", items=items), lang)
    if kind == "reset":
        store.reset_household(code)
        return _result(store.get_state(code), "reset", commands.cmsg(lang, "reset_done"), lang)
    state = store.get_state(code)
    if kind == "call":
        number = pending.get("number") if pending.get("number") in HELPLINES else "1967"
        return _result(state, "calling", commands.cmsg(lang, "calling", number=number), lang, ui={"call": number})
    pack = store.build_grievance(code, member["id"], "other", "")
    url = f"https://wa.me/{WHATSAPP_NUMBER}?text={quote(pack['text'] if pack else '')}"
    return _result(state, "whatsapp", commands.cmsg(lang, "wa_open"), lang, ui={"open": url})


def _build_collection_draft(code: str, member: dict, parsed: Parsed, lang: str, text: str, state: dict) -> dict:
    offset = min(0, parsed.date_offset or 0)
    when = store.today_ist() + timedelta(days=offset)
    location = canonical_place(parsed.location) if parsed.location else member["location"]
    items = rules.merge_items(parsed.items)
    warnings = store.check_draft(code, member["id"], items, location, when)
    draft = {
        "kind": "collection", "member_id": member["id"], "member_name": member["name"], "items": items, "location": location,
        "transaction_date": when.isoformat(), "source_text": text, "language": lang, "warnings": warnings,
    }
    response = _warn_text(lang, warnings) + msg(
        lang, "draft", items=describe_items(lang, items), place=place_label(lang, location),
        who=member_label(lang, member["id"], member["name"]), when=_when_text(lang, offset, when),
    )
    return _result(state, "confirm_collection", response, lang, draft=draft)


async def _confirm(code: str, member: dict, pending: dict, lang: str) -> dict:
    kind = pending.get("kind")
    if kind in CMD_KINDS:
        return await _confirm_command(code, member, pending, lang)
    if kind == "undo":
        rows = store.void_batch(code, str(pending.get("batch_id")), member["id"])
        state = store.get_state(code)
        return _result(state, "undone", msg(lang, "undone", items=describe_items(lang, rows)), lang)
    draft = {**pending, "replaces_batch": pending.get("replaces_batch") if kind == "correction" else None}
    result = store.save_collection(code, draft)
    state = store.get_state(code)
    return _result(state, "saved", _saved_reply(lang, result, kind == "correction"), lang, saved=result)


def _clarify(state: dict, parsed: Parsed, lang: str) -> dict:
    if parsed.status == "need_grain":
        partial = {"items": parsed.items, "location": parsed.location, "date_offset": parsed.date_offset}
        return _result(state, "clarify", msg(lang, "need_grain"), lang, partial=partial)
    if parsed.status == "need_qty":
        grains = join_phrases(lang, [grain_label(lang, i["commodity"]) for i in parsed.items])
        partial = {"items": parsed.items, "location": parsed.location, "date_offset": parsed.date_offset}
        return _result(state, "clarify", msg(lang, "need_qty", grains=grains), lang, partial=partial)
    key = {"bad_qty": "bad_qty", "multi_loc": "multi_loc"}.get(parsed.status, "need_each")
    return _result(state, "clarify", msg(lang, key), lang)


def _last_summary(code: str, member_id: str, lang: str) -> Optional[str]:
    lb = store.last_batch(code, member_id)
    return describe_items("en", lb["items"]) + f" in {lb['location']}" if lb else None


async def confirm(code: str, draft: dict, language: str) -> dict:
    """Confirm a draft by button (the spoken path goes through handle)."""
    state = store.get_state(code)
    if state is None:
        raise store.StoreError("Unknown household")
    member = next((m for m in state["members"] if m["id"] == draft.get("member_id")), None)
    if member is None:
        raise store.StoreError("Unknown household member")
    if draft.get("kind") not in PENDING_KINDS:
        raise store.StoreError("The details are incomplete")
    return await _confirm(state["household"]["code"], member, draft, lang_of(language))


async def handle(code: str, member_id: str, transcript: str, language: str, context: Optional[dict] = None) -> dict:
    lang = lang_of(language)
    state = store.get_state(code)
    if state is None:
        raise store.StoreError("Unknown household")
    member = next((m for m in state["members"] if m["id"] == member_id), None)
    if member is None:
        raise store.StoreError("Unknown household member")
    code = state["household"]["code"]
    text = " ".join((transcript or "").split())[:500]
    ctx = context or {}
    places = [m["location"] for m in state["members"]]
    pending = ctx.get("pending") if isinstance(ctx.get("pending"), dict) else None

    if pending and pending.get("kind") in PENDING_KINDS:
        decision = rules.yes_no(text)
        if pending["kind"] in ("collection", "correction"):
            attempt = rules.parse(text, places, kb.match)
            if attempt.intent in ("record", "correct_last") and attempt.status == "ok" and decision is not True:
                draft_result = _build_collection_draft(code, next((m for m in state["members"] if m["id"] == pending.get("member_id")), member), attempt, lang, text, state)
                if pending["kind"] == "correction":
                    draft_result["draft"]["kind"], draft_result["draft"]["replaces_batch"] = "correction", pending.get("replaces_batch")
                return draft_result
        if decision is True:
            return await _confirm(code, member, pending, lang)
        if decision is False:
            return _result(state, "cancelled", msg(lang, "cancel") if pending["kind"] in ("collection", "correction", "undo") else commands.cmsg(lang, "cancelled"), lang)
        return _result(state, "await_confirm", msg(lang, "yesno"), lang, keep_pending=True)

    parsed: Optional[Parsed] = None
    partial = ctx.get("partial") if isinstance(ctx.get("partial"), dict) else None
    if partial and partial.get("kind") == "member":
        return _member_slot(state, member, partial, text, lang)
    if partial:
        comp = rules.complete_partial(partial, rules.extract(rules.normalise(text)))
        if comp:
            items, status = comp
            parsed = Parsed(intent="clarify", items=items, status=status, location=partial.get("location"), date_offset=partial.get("date_offset"), confident=True)
            if status == "ok":
                if any(not 0 < i["quantity"] <= rules.MAX_QTY for i in items):
                    parsed.status = "bad_qty"
                else:
                    parsed.intent = "record"
    if parsed is None:
        quick = chat.offline_reply(text, lang)
        if quick is not None:
            return _result(state, quick[0], quick[1], lang, ai={"used": False})
        cmd = commands.detect(text, state["members"])
        parsed = Parsed(intent="cmd", cmd=cmd.as_dict(), confident=True) if cmd else rules.parse(text, places, kb.match)

    ai_info: dict = {"used": False}
    half_understood = parsed.intent == "clarify" and parsed.status in ("need_grain", "need_qty", "need_each")
    first_names = {m["name"].split()[0].lower() for m in state["members"]}
    norm_text = rules.normalise(text)
    detail = (parsed.intent in ("balance", "history", "entitlement") and (
        any(n in rules.tokens(norm_text) for n in first_names) or rules.has_any(norm_text, DETAIL_CUES))) or (
        parsed.intent == "problem" and rules.has_any(norm_text, ["which", "where", "how many", "how often", "why", "when", "कितनी बार", "किस जगह", "कहाँ"]))
    ai_unreachable = False
    if (not parsed.confident or half_understood or detail) and ai.providers():
        last = _last_summary(code, member_id, lang)
        ai_ctx = {
            "today": store.today_ist().isoformat(), "last": last, "speaker": f"{member['name']} ({member['role']}, in {member['location']})",
            "history": ctx.get("history"), "data": _data_snapshot(state),
        }
        ai_parsed, provider = await ai.nlu(text, lang, ai_ctx)
        if ai_parsed is not None:
            parsed, ai_info = ai_parsed, {"used": True, "provider": provider}
        elif provider is None:
            ai_unreachable = True

    intent = parsed.intent
    if intent == "cmd":
        out = _run_command(code, member, state, parsed.cmd or {"cmd": ""}, lang, text)
    elif intent == "record":
        out = _build_collection_draft(code, member, parsed, lang, text, state)
    elif intent == "correct_last":
        lb = store.last_batch(code, member_id)
        if not lb:
            out = _result(state, "clarify", msg(lang, "no_entry"), lang)
        else:
            owner = next((m for m in state["members"] if m["id"] == lb["member_id"]), member)
            out = _build_collection_draft(code, owner, parsed, lang, text, state)
            when = lb["transaction_date"] if parsed.date_offset is None else out["draft"]["transaction_date"]
            out["draft"].update({"kind": "correction", "replaces_batch": lb["batch_id"], "transaction_date": when,
                                 "location": canonical_place(parsed.location) if parsed.location else lb["location"]})
            out["response"] = msg(lang, "draft_fix", old=describe_items(lang, lb["items"]), new=describe_items(lang, out["draft"]["items"]))
            out["intent"] = "confirm_correction"
    elif intent == "undo_last":
        lb = store.last_batch(code, member_id)
        if not lb:
            out = _result(state, "clarify", msg(lang, "no_entry"), lang)
        else:
            draft = {"kind": "undo", "batch_id": lb["batch_id"], "member_id": lb["member_id"], "member_name": lb["member_name"], "items": lb["items"], "location": lb["location"], "transaction_date": lb["transaction_date"]}
            out = _result(state, "confirm_undo", msg(lang, "draft_undo", items=describe_items(lang, lb["items"]), who=member_label(lang, lb["member_id"], lb["member_name"])), lang, draft=draft)
    elif intent == "clarify":
        out = _clarify(state, parsed, lang)
    elif intent == "balance":
        out = _result(state, "balance", _balance_reply(lang, state), lang)
    elif intent == "history":
        out = _result(state, "history", _history_reply(lang, state), lang)
    elif intent == "entitlement":
        ent = [{"commodity": c["key"], "quantity": c["entitlement"]} for c in state["commodities"]]
        out = _result(state, "entitlement", msg(lang, "ent_line", items=describe_items(lang, ent)) + " " + msg(lang, "ent_note"), lang)
    elif intent == "problem":
        category = parsed.category or "other"
        pack = store.build_grievance(code, member_id, category, text)
        store.save_grievance(code, member_id, category, text)
        out = _result(store.get_state(code), "problem", msg(lang, "problem"), lang, sheet={"type": "grievance", "pack": pack})
    elif intent == "faq":
        if parsed.answer:
            out = _result(state, "faq", parsed.answer, lang)
        elif parsed.topic:
            answer, alang = kb.answer(parsed.topic, lang)
            out = _result(state, "faq", answer, alang)
        else:
            out = _result(state, "faq", msg(lang, "kb_none"), lang)
    elif intent == "navigate":
        out = _result(state, "navigate", msg(lang, "nav", view=view_label(lang, parsed.view or "overview")), lang, ui={"view": parsed.view})
    elif intent in ("help", "greet", "thanks"):
        key = {"help": "help", "greet": "greet", "thanks": "thanks"}[intent]
        out = _result(state, intent, parsed.answer or (commands.cmsg(lang, "caps") if intent == "help" else msg(lang, key)), lang)
    elif intent == "chat":
        reply = parsed.answer or msg(lang, "unknown")
        out = _result(state, "chat", reply if parsed.on_topic else f"{reply} {chat.nudge(lang)}", lang)
    else:
        out = _result(state, "unknown", chat.cmsg(lang, "busy") if ai_unreachable else msg(lang, "unknown"), lang)
    out["ai"] = ai_info
    return out
