from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .database import get_state, init_db, reset_reported_transactions, save_reported_collection
from .voice_engine import describe_items, grain_label, member_label, parse_voice_command, place_label

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(
    title="HISSA - Voice-first ration companion",
    description="A no-secret-key prototype using simulated household and ePoS records.",
    version="0.2.0",
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


class CommandRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=500)
    member_id: str = "ramesh"
    language: str = "hi"


class ConfirmRequest(BaseModel):
    draft: dict


class MemberRequest(BaseModel):
    member_id: str = "ramesh"


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "app": "HISSA", "secrets_required": False}


@app.get("/api/state")
def state():
    return get_state()


def _balance_reply(language: str, state_data: dict) -> str:
    rice = state_data["balances"]["rice"]
    wheat = state_data["balances"]["wheat"]
    if language == "en":
        return (
            "For this illustrative demo household: official records show "
            f"{rice['official_remaining']:g} kg rice and {wheat['official_remaining']:g} kg wheat remaining. "
            "Based only on collections reported by family members to HISSA, the calculated amounts are "
            f"{rice['family_reported_remaining']:g} kg rice and {wheat['family_reported_remaining']:g} kg wheat. "
            "These are two different views; the family-reported amount is not an official balance."
        )
    if language == "bho":
        return (
            f"सरकारी डेमो रिकॉर्ड में {rice['official_remaining']:g} किलो चावल आ {wheat['official_remaining']:g} किलो गेहूँ बाकी देखावल गइल बा। "
            f"परिवार के बतावल जानकारी के हिसाब से {rice['family_reported_remaining']:g} किलो चावल आ {wheat['family_reported_remaining']:g} किलो गेहूँ के हिसाब बनत बा। "
            "ई दुनो अलग-अलग हिसाब हउवन; परिवार के बतावल मात्रा सरकारी शेष के प्रमाण नइखे।"
        )
    if language == "mr":
        return (
            f"या नमुना कुटुंबासाठी अधिकृत डेमो नोंदीनुसार {rice['official_remaining']:g} किलो तांदूळ आणि {wheat['official_remaining']:g} किलो गहू शिल्लक आहे. "
            f"कुटुंबाने HISSA ला सांगितलेल्या नोंदींनुसार {rice['family_reported_remaining']:g} किलो तांदूळ आणि {wheat['family_reported_remaining']:g} किलो गव्हाचा अंदाज आहे. "
            "हे दोन वेगळे हिशेब आहेत; कुटुंबाने सांगितलेली मात्रा ही अधिकृत शिल्लक नाही."
        )
    return (
        f"डेमो सरकारी रिकॉर्ड के अनुसार {rice['official_remaining']:g} किलो चावल और {wheat['official_remaining']:g} किलो गेहूँ बाकी दिखता है। "
        f"परिवार द्वारा HISSA को बताई गई प्रविष्टियों के आधार पर {rice['family_reported_remaining']:g} किलो चावल और {wheat['family_reported_remaining']:g} किलो गेहूँ का हिसाब बनता है। "
        "ये दोनों अलग-अलग हिसाब हैं। परिवार द्वारा बताई गई मात्रा सरकारी शेष का प्रमाण नहीं है।"
    )


_HISTORY_TEXT = {
    "en": ("Latest family-reported entries: ", "There are no family-reported entries yet. Demo official transactions are shown separately on the screen."),
    "hi": ("परिवार द्वारा बताई गई हाल की प्रविष्टियाँ: ", "परिवार द्वारा बताई गई कोई प्रविष्टि अभी दर्ज नहीं है। सरकारी डेमो लेन-देन स्क्रीन पर अलग दिखाए गए हैं।"),
    "bho": ("परिवार के बतावल नया जानकारी: ", "परिवार के बतावल कवनो जानकारी अभी दर्ज नइखे। सरकारी डेमो लेन-देन नीचे अलग देखावल गइल बा।"),
    "mr": ("कुटुंबाने सांगितलेल्या अलीकडील नोंदी: ", "अजून कुटुंबाने सांगितलेली कोणतीही नोंद नाही. अधिकृत डेमो व्यवहार खाली वेगळे दाखवले आहेत."),
}


def _history_reply(language: str, state_data: dict) -> str:
    lang = language if language in _HISTORY_TEXT else "hi"
    prefix, empty = _HISTORY_TEXT[lang]
    records = []
    for row in state_data["reported_transactions"][:3]:
        items = describe_items(lang, [{"commodity": row["commodity"], "quantity": row["quantity"]}])
        member = member_label(lang, row["member_id"], row["member_name"])
        records.append(f"{items}, {member}, {place_label(lang, row['location'])}")
    if not records:
        return empty
    return prefix + "; ".join(records) + "."


_SAVED_TEXT = {
    "en": {
        "saved": "Your family-reported collection is saved: {items}. It is compared with the available simulated official record.",
        "diff": "For {grain}, the demo official record shows {official:g} kilograms, while the family report says {reported:g} kilograms. Difference: {difference:g} kilograms.",
        "match": "For {grain}, the amount matches the demo official record.",
        "unmatched": "No matching simulated official transaction was found for {grain}, so it is still family-reported and unverified.",
        "advice": "Please verify any difference with the receipt or the fair-price shop. A difference is not proof of wrongdoing.",
    },
    "hi": {
        "saved": "आपकी बताई हुई राशन प्रविष्टि दर्ज हो गई है: {items}। इसकी तुलना उपलब्ध डेमो सरकारी रिकॉर्ड से की गई है।",
        "diff": "{grain} के लिए डेमो सरकारी रिकॉर्ड में {official:g} किलो है, जबकि परिवार ने {reported:g} किलो बताया है। {difference:g} किलो का अंतर है।",
        "match": "{grain} की मात्रा डेमो सरकारी रिकॉर्ड से मेल खाती है।",
        "unmatched": "{grain} के लिए कोई मेल खाता डेमो सरकारी लेन-देन नहीं मिला, इसलिए यह अभी परिवार द्वारा बताई गई, असत्यापित प्रविष्टि है।",
        "advice": "अंतर होने पर रसीद या राशन दुकान से जाँच करें। यह गड़बड़ी का प्रमाण नहीं है।",
    },
    "bho": {
        "saved": "रउरा बतावल राशन दर्ज हो गइल बा: {items}। एकर तुलना उपलब्ध डेमो सरकारी रिकॉर्ड से कइल गइल बा।",
        "diff": "{grain} खातिर डेमो सरकारी रिकॉर्ड में {official:g} किलो बा, जबकि परिवार {reported:g} किलो बतवले बा। {difference:g} किलो के अंतर बा।",
        "match": "{grain} के मात्रा डेमो सरकारी रिकॉर्ड से मेल खात बा।",
        "unmatched": "{grain} खातिर मेल खात डेमो सरकारी लेन-देन ना मिलल, एही से ई अभी परिवार के बतावल, बिना जाँचल जानकारी बा।",
        "advice": "अंतर होखे त रसीद भा राशन दुकान से जाँच करीं। ई गड़बड़ी के सबूत नइखे।",
    },
    "mr": {
        "saved": "तुम्ही सांगितलेली रेशनची नोंद जतन केली आहे: {items}. तिची उपलब्ध डेमो अधिकृत नोंदीशी तुलना केली आहे.",
        "diff": "{grain}: डेमो अधिकृत नोंदीत {official:g} किलो आहे, तर कुटुंबाने {reported:g} किलो सांगितले. फरक {difference:g} किलो आहे.",
        "match": "{grain}: प्रमाण डेमो अधिकृत नोंदीशी जुळते.",
        "unmatched": "{grain}: जुळणारा डेमो अधिकृत व्यवहार आढळला नाही, त्यामुळे ही नोंद अजून कुटुंबाने सांगितलेली आणि पडताळणी न झालेली आहे.",
        "advice": "फरक असल्यास पावती किंवा रास्त भाव दुकानाकडून पडताळणी करा. हा गैरप्रकाराचा पुरावा नाही.",
    },
}


def _saved_reply(language: str, result: dict) -> str:
    lang = language if language in _SAVED_TEXT else "hi"
    text = _SAVED_TEXT[lang]
    reported = [entry["reported"] for entry in result["items"]]
    sentences = [text["saved"].format(items=describe_items(lang, reported))]
    needs_advice = False
    for entry in result["items"]:
        grain = grain_label(lang, entry["reported"]["commodity"])
        if entry["status"] == "needs_verification":
            needs_advice = True
            sentences.append(text["diff"].format(
                grain=grain, official=entry["official_match"]["quantity"],
                reported=entry["reported"]["quantity"], difference=entry["difference"],
            ))
        elif entry["status"] == "matched":
            sentences.append(text["match"].format(grain=grain))
        else:
            sentences.append(text["unmatched"].format(grain=grain))
    if needs_advice:
        sentences.append(text["advice"])
    return " ".join(sentences)


@app.post("/api/command")
def command(request: CommandRequest):
    state_data = get_state()
    member = next((m for m in state_data["household"]["members"] if m["id"] == request.member_id), None)
    if not member:
        raise HTTPException(status_code=400, detail="Unknown household member")
    result = parse_voice_command(
        request.transcript,
        language=request.language,
        member_location=member["location"],
        member_id=member["id"],
        member_name=member["name"],
    ).to_dict()
    if result["intent"] == "balance":
        result["response"] = _balance_reply(request.language, state_data)
    elif result["intent"] == "history":
        result["response"] = _history_reply(request.language, state_data)
    return {**result, "state": state_data}


@app.post("/api/confirm")
def confirm(request: ConfirmRequest):
    draft = request.draft
    required = {"member_id", "member_name", "location", "transaction_date", "source_text"}
    if not required.issubset(draft.keys()):
        raise HTTPException(status_code=400, detail="The collection details are incomplete")
    try:
        result = save_reported_collection(draft)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    response = _saved_reply(draft.get("language", "hi"), result)
    return {"result": result, "response": response, "state": get_state()}


@app.post("/api/reset")
def reset_demo():
    reset_reported_transactions()
    return {"message": "Family-reported demo entries cleared. Official demo records remain unchanged.", "state": get_state()}
