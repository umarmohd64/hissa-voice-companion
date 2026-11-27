from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .database import get_state, init_db, reset_reported_transactions, save_reported_transaction
from .voice_engine import parse_voice_command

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


def _history_reply(language: str, state_data: dict) -> str:
    records = []
    for row in state_data["reported_transactions"][:3]:
        grain = "rice" if row["commodity"] == "rice" else "wheat"
        records.append(f"{row['quantity']:g} kg {grain} - {row['member_name']} - {row['location']}")
    if not records:
        if language == "mr":
            return "अजून कुटुंबाने सांगितलेली कोणतीही नोंद नाही. अधिकृत डेमो व्यवहार खाली वेगळे दाखवले आहेत."
        if language == "bho":
            return "परिवार के बतावल कवनो जानकारी अभी दर्ज नइखे। सरकारी डेमो लेन-देन नीचे अलग देखावल गइल बा।"
        if language == "en":
            return "There are no family-reported entries yet. Demo official transactions are shown separately on the screen."
        return "परिवार द्वारा बताई गई कोई प्रविष्टि अभी दर्ज नहीं है। सरकारी डेमो लेन-देन स्क्रीन पर अलग दिखाए गए हैं।"
    return "Latest family-reported entries: " + "; ".join(records) + "."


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
    required = {"member_id", "member_name", "commodity", "quantity", "location", "transaction_date", "source_text"}
    if not required.issubset(draft.keys()):
        raise HTTPException(status_code=400, detail="The collection details are incomplete")
    try:
        result = save_reported_transaction(draft)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    language = draft.get("language", "hi")
    response = {
        "en": "Your family-reported collection is saved. It is compared with the available simulated official record.",
        "hi": "आपकी बताई हुई राशन प्रविष्टि दर्ज हो गई है। इसकी तुलना उपलब्ध डेमो सरकारी रिकॉर्ड से की गई है।",
        "bho": "रउरा बतावल राशन दर्ज हो गइल बा। एकर तुलना उपलब्ध डेमो सरकारी रिकॉर्ड से कइल गइल बा।",
        "mr": "तुम्ही सांगितलेली रेशनची नोंद जतन केली आहे. तिची उपलब्ध डेमो अधिकृत नोंदीशी तुलना केली आहे.",
    }.get(language, "आपकी बताई हुई राशन प्रविष्टि दर्ज हो गई है।")
    if result["status"] == "needs_verification":
        official_qty = result["official_match"]["quantity"]
        reported_qty = result["reported"]["quantity"]
        difference = result["difference"]
        if language == "en":
            response += f" The demo official record shows {official_qty:g} kg, while the family report says {reported_qty:g} kg. Difference: {difference:g} kg. Please verify it with the receipt or the fair-price shop; this is not proof of wrongdoing."
        elif language == "mr":
            response += f" डेमो अधिकृत नोंदीत {official_qty:g} किलो आहे, तर कुटुंबाने {reported_qty:g} किलो सांगितले. फरक {difference:g} किलो आहे. पावती किंवा रास्त भाव दुकानाकडून पडताळणी करा; हा गैरप्रकाराचा पुरावा नाही."
        elif language == "bho":
            response += f" डेमो सरकारी रिकॉर्ड में {official_qty:g} किलो बा, जबकि परिवार {reported_qty:g} किलो बतवले बा। {difference:g} किलो के अंतर बा। रसीद भा राशन दुकान से जाँच करीं; ई गड़बड़ी के सबूत नइखे।"
        else:
            response += f" डेमो सरकारी रिकॉर्ड में {official_qty:g} किलो है, जबकि परिवार ने {reported_qty:g} किलो बताया है। {difference:g} किलो का अंतर है। रसीद या राशन दुकान से जाँच करें; यह गड़बड़ी का प्रमाण नहीं है।"
    elif result["status"] == "awaiting_official_match":
        response += " No matching simulated official transaction was found, so this entry is still family-reported and unverified."

    updated = get_state()
    return {"result": result, "response": response, "state": updated}


@app.post("/api/reset")
def reset_demo():
    reset_reported_transactions()
    return {"message": "Family-reported demo entries cleared. Official demo records remain unchanged.", "state": get_state()}
