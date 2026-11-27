"""Deterministic multilingual intent parser for the HISSA hackathon prototype.

This is deliberately keyless and transparent. It is not a production ASR model;
transcription is handled by the browser's Web Speech API and this module maps the
transcript to a small set of safe, confirmable actions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Optional


@dataclass
class VoiceIntent:
    intent: str
    response: str
    draft: Optional[dict] = None

    def to_dict(self) -> dict:
        return asdict(self)


NUMBER_WORDS = {
    # Hindi / Bhojpuri (Devanagari)
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5,
    "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10,
    "ग्यारह": 11, "बारह": 12, "पंद्रह": 15, "बीस": 20,
    # Common Hinglish transliterations
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4,
    "paanch": 5, "panch": 5, "chhah": 6, "saat": 7,
    "aath": 8, "ath": 8, "nau": 9, "das": 10,
    # Marathi
    "अकरा": 11, "बारा": 12, "पंधरा": 15, "वीस": 20,
}

COMMODITIES = {
    "rice": ["rice", "chawal", "chaawal", "चावल", "चाउर", "भात", "तांदूळ", "तांदुळ"],
    "wheat": ["wheat", "गेहूं", "गेहूँ", "गेहू", "गहू", "गहूं", "gehun", "gehu"],
}

LOCATION_ALIASES = {
    "Surat": ["surat", "सूरत"],
    "Ballia": ["ballia", "बलिया"],
    "Lucknow": ["lucknow", "लखनऊ"],
    "Mumbai": ["mumbai", "मुंबई"],
}

BALANCE_TERMS = [
    "remaining", "balance", "left", "how much", "kitna", "kitne",
    "कितना", "कितनी", "कतना", "कतनी", "बाकी", "बचा", "बची",
    "शिल्लक", "उरले", "उरलं", "किती", "काय बाकी", "कितना राशन",
]
HISTORY_TERMS = ["history", "transactions", "record", "इतिहास", "लेखा", "रसीद", "दिखाओ", "दाखवा"]
HELP_TERMS = ["help", "मदद", "सहायता", "काय करू", "क्या करूं"]


def _normalise(text: str) -> str:
    text = (text or "").strip().lower()
    text = text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    text = re.sub(r"[\u200b\ufeff]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text


def _extract_quantity(text: str) -> Optional[float]:
    # Prefer explicit digits (including decimals) to avoid interpreting unrelated numbers.
    match = re.search(r"(?<!\w)(\d+(?:[.,]\d+)?)\s*(?:kg|kgs|kilo|kilos|किलो|किग्रा)?", text)
    if match:
        try:
            return float(match.group(1).replace(",", "."))
        except ValueError:
            return None
    tokens = re.findall(r"[A-Za-z]+|[\u0900-\u097F]+", text)
    for token in tokens:
        if token in NUMBER_WORDS:
            return float(NUMBER_WORDS[token])
    return None


def _extract_commodity(text: str) -> Optional[str]:
    for commodity, aliases in COMMODITIES.items():
        if any(alias in text for alias in aliases):
            return commodity
    return None


def _extract_location(text: str, default_location: str) -> str:
    for location, aliases in LOCATION_ALIASES.items():
        if any(alias in text for alias in aliases):
            return location
    return default_location


def _localized(lang: str, key: str, **values: object) -> str:
    """Short, plain-language responses; Bhojpuri uses a Hindi-ASR locale fallback."""
    messages = {
        "en": {
            "balance": "Here is your household's balance. I am showing the official-record balance separately from the balance calculated from family-reported collections.",
            "history": "Here are the latest household records. Official transactions and family-reported entries are shown separately.",
            "help": "You can say: I collected 8 kilos of rice in Surat today. Or ask: How much ration is left?",
            "unknown": "I did not understand that yet. You can tell me a quantity and grain, or ask how much is left. Please try one short sentence.",
            "draft": "I heard that you collected {quantity:g} kilograms of {commodity} in {location}. Should I add this as a family-reported collection? Say yes to confirm or no to cancel.",
            "saved": "Your family-reported collection has been saved. I have compared it with the available demo official record. Any difference is marked for verification, not treated as proof of a problem.",
            "cancel": "No entry was saved. You can try again whenever you are ready.",
            "need_quantity": "I heard the grain, but not a clear quantity. How many kilograms did you receive?",
            "need_commodity": "I heard a quantity, but not which grain. Was it rice or wheat?",
        },
        "hi": {
            "balance": "आपके परिवार का राशन विवरण यह है। सरकारी रिकॉर्ड का शेष और परिवार द्वारा बताई गई मात्रा का हिसाब अलग-अलग दिखाया गया है।",
            "history": "परिवार के हाल के रिकॉर्ड यहाँ हैं। सरकारी लेन-देन और परिवार द्वारा बताई गई प्रविष्टियाँ अलग दिखाई गई हैं।",
            "help": "आप कह सकते हैं: मैंने आज सूरत में 8 किलो चावल लिया है। या पूछ सकते हैं: हमारे परिवार का कितना राशन बाकी है?",
            "unknown": "मुझे यह बात पूरी तरह समझ नहीं आई। आप अनाज और मात्रा बताइए, या पूछिए कि कितना राशन बाकी है। कृपया छोटा वाक्य बोलें।",
            "draft": "आपने {location} में {quantity:g} किलो {commodity_hi} लेने की बात कही है। क्या इसे परिवार द्वारा बताई गई मात्रा के रूप में दर्ज करूँ? पुष्टि के लिए हाँ और रद्द करने के लिए नहीं कहें।",
            "saved": "आपकी बताई हुई राशन प्रविष्टि दर्ज हो गई है। मैंने उपलब्ध डेमो सरकारी रिकॉर्ड से इसकी तुलना की है। अंतर होने पर उसे जाँच के लिए दिखाया जाएगा, आरोप के रूप में नहीं।",
            "cancel": "कोई नई प्रविष्टि दर्ज नहीं की गई। आप चाहें तो दोबारा बोल सकते हैं।",
            "need_quantity": "अनाज समझ आया, लेकिन मात्रा स्पष्ट नहीं है। कितने किलो मिले?",
            "need_commodity": "मात्रा समझ आई, लेकिन अनाज स्पष्ट नहीं है। चावल था या गेहूँ?",
        },
        "bho": {
            "balance": "रउरा परिवार के राशन के हिसाब ई बा। सरकारी रिकॉर्ड आ परिवार के बतावल मात्रा अलग-अलग देखावल गइल बा।",
            "history": "परिवार के नया रिकॉर्ड ईहाँ बा। सरकारी लेन-देन आ परिवार के बतावल जानकारी अलग-अलग बा।",
            "help": "रउरा कह सकत बानी: आज सूरत में 8 किलो चावल मिलल। या पूछीं: हमार परिवार के कतना राशन बाकी बा?",
            "unknown": "हम ठीक से ना समझ पवनी। अनाज आ मात्रा बताईं, भा पूछीं कि कतना राशन बाकी बा। छोट वाक्य बोल के फेर कोशिश करीं।",
            "draft": "रउआ {location} में {quantity:g} किलो {commodity_hi} लेवे के बात कहनी। का एकरा परिवार के बतावल जानकारी के रूप में दर्ज करीं? हाँ कह के पुष्टि करीं, ना कह के रद्द करीं।",
            "saved": "रउरा बतावल राशन दर्ज हो गइल बा। उपलब्ध डेमो सरकारी रिकॉर्ड से तुलना कइल गइल बा। अंतर के जाँच जरूरी बा; ई अपने-आप गड़बड़ी के सबूत नइखे।",
            "cancel": "कवनो नया जानकारी दर्ज नइखे भइल। रउरा फेर से कोशिश कर सकत बानी।",
            "need_quantity": "अनाज समझ में आइल, बाकिर मात्रा साफ नइखे। कतना किलो मिलल?",
            "need_commodity": "मात्रा समझ में आइल, बाकिर अनाज साफ नइखे। चावल मिलल कि गेहूँ?",
        },
        "mr": {
            "balance": "तुमच्या कुटुंबाचा रेशनचा तपशील हा आहे. अधिकृत नोंद आणि कुटुंबाने सांगितलेल्या प्रमाणाचा हिशेब वेगळा दाखवला आहे.",
            "history": "कुटुंबाच्या अलीकडील नोंदी येथे आहेत. अधिकृत व्यवहार आणि कुटुंबाने सांगितलेल्या नोंदी वेगळ्या दाखवल्या आहेत.",
            "help": "तुम्ही म्हणू शकता: आज सुरतमध्ये मला 8 किलो तांदूळ मिळाला. किंवा विचारा: आमचे किती रेशन बाकी आहे?",
            "unknown": "मला ते नीट समजले नाही. धान्य आणि प्रमाण सांगा किंवा किती रेशन बाकी आहे ते विचारा. कृपया छोटे वाक्य बोला.",
            "draft": "तुम्ही {location} येथे {quantity:g} किलो {commodity_mr} घेतल्याचे सांगितले. ही कुटुंबाने सांगितलेली नोंद म्हणून जतन करू का? हो म्हणा किंवा रद्द करण्यासाठी नाही म्हणा.",
            "saved": "तुम्ही सांगितलेली रेशनची नोंद जतन केली आहे. उपलब्ध डेमो अधिकृत नोंदीशी तुलना केली आहे. फरक असल्यास तो पडताळणीसाठी दाखवला जाईल.",
            "cancel": "नवीन नोंद जतन केलेली नाही. तुम्ही पुन्हा प्रयत्न करू शकता.",
            "need_quantity": "धान्य समजले, पण प्रमाण स्पष्ट नाही. किती किलो मिळाले?",
            "need_commodity": "प्रमाण समजले, पण धान्य स्पष्ट नाही. तांदूळ की गहू?",
        },
    }
    language = lang if lang in messages else "hi"
    template = messages[language][key]
    return template.format(**values)


def parse_voice_command(
    transcript: str,
    language: str = "hi",
    member_location: str = "Ballia",
    member_id: str = "ramesh",
    member_name: str = "Ramesh Kumar",
) -> VoiceIntent:
    """Map one transcript to a safe intent. Collections are drafts until confirmed."""
    text = _normalise(transcript)
    if not text:
        return VoiceIntent("unknown", _localized(language, "unknown"))

    # Check collection phrases first because a sentence can contain both a grain and balance-like words.
    quantity = _extract_quantity(text)
    commodity = _extract_commodity(text)
    collection_verb = any(term in text for term in [
        "liya", "liyaa", "liye", "le liya", "mila", "mili", "mila hai", "received", "collected", "got",
        "लिया", "लिए", "ले लिया", "मिला", "मिली", "लेले", "लिहले", "घेतला", "मिळाला", "मिळाले", "घेतले",
    ])
    # A clear quantity + grain is enough to offer a draft; this accommodates natural utterances.
    if quantity is not None and commodity is not None and (collection_verb or "kg" in text or "किलो" in text or "किग्रा" in text):
        if quantity <= 0 or quantity > 100:
            return VoiceIntent("clarify", "Please tell me a quantity between 0 and 100 kilograms.")
        location = _extract_location(text, member_location)
        commodity_hi = "चावल" if commodity == "rice" else "गेहूँ"
        commodity_mr = "तांदूळ" if commodity == "rice" else "गहू"
        draft = {
            "member_id": member_id,
            "member_name": member_name,
            "commodity": commodity,
            "quantity": quantity,
            "location": location,
            "transaction_date": datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat(),
            "source_text": transcript,
            "language": language,
        }
        response = _localized(
            language, "draft", quantity=quantity, location=location,
            commodity_hi=commodity_hi, commodity_mr=commodity_mr, commodity=commodity,
        )
        return VoiceIntent("confirm_collection", response, draft)

    if quantity is not None and commodity is None:
        return VoiceIntent("clarify_commodity", _localized(language, "need_commodity"))
    if commodity is not None and quantity is None and collection_verb:
        return VoiceIntent("clarify_quantity", _localized(language, "need_quantity"))

    if any(term in text for term in BALANCE_TERMS):
        return VoiceIntent("balance", _localized(language, "balance"))
    if any(term in text for term in HISTORY_TERMS):
        return VoiceIntent("history", _localized(language, "history"))
    if any(term in text for term in HELP_TERMS):
        return VoiceIntent("help", _localized(language, "help"))

    return VoiceIntent("unknown", _localized(language, "unknown"))


def confirmation_intent(transcript: str) -> Optional[bool]:
    """Return True for confirm, False for cancel, None when ambiguous."""
    text = _normalise(transcript)
    yes = ["yes", "haan", "ha", "हाँ", "हां", "जी", "ठीक", "ठीक है", "कर दो", "दर्ज करो", "हो", "होय", "बरं"]
    no = ["no", "nahi", "nahin", "नहीं", "ना", "मत", "रद्द", "cancel", "नको"]
    if any(word in text for word in yes):
        return True
    if any(word in text for word in no):
        return False
    return None
