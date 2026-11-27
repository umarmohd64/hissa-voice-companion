"""Deterministic multilingual intent parser for the HISSA hackathon prototype.

This is deliberately keyless and transparent. It is not a production ASR model;
transcription is handled by the browser's Web Speech API and this module maps the
transcript to a small set of safe, confirmable actions.

A single utterance may mention several ration items ("15 kg rice and 5 kg wheat").
Every quantity and grain is located in the text, paired by proximity, and returned
together as one draft that the user must confirm before anything is saved.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import datetime
from itertools import permutations
from typing import Optional
from zoneinfo import ZoneInfo

MAX_ITEMS = 4
MAX_QUANTITY_KG = 100

# Python's \w does not cover Devanagari vowel signs, so word boundaries are explicit.
WORD = r"[\w\u0900-\u097F]"


@dataclass
class VoiceIntent:
    intent: str
    response: str
    draft: Optional[dict] = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class _Span:
    start: int
    end: int
    value: object
    has_unit: bool = False


ENGLISH_ONES = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
ENGLISH_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}

INDIC_NUMBER_WORDS = {
    # Hindi / Bhojpuri (Devanagari)
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5,
    "छह": 6, "छः": 6, "छे": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10,
    "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14, "पंद्रह": 15, "सोलह": 16,
    "सत्रह": 17, "अठारह": 18, "उन्नीस": 19, "बीस": 20, "पच्चीस": 25, "तीस": 30,
    "चालीस": 40, "पचास": 50, "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90, "सौ": 100,
    # Marathi
    "दोन": 2, "पाच": 5, "सहा": 6, "नऊ": 9, "दहा": 10, "अकरा": 11, "बारा": 12,
    "तेरा": 13, "चौदा": 14, "पंधरा": 15, "सोळा": 16, "सतरा": 17, "अठरा": 18,
    "एकोणीस": 19, "वीस": 20, "पंचवीस": 25, "चाळीस": 40, "पन्नास": 50, "शंभर": 100,
    # Common Hinglish transliterations
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4,
    "paanch": 5, "panch": 5, "chhah": 6, "saat": 7,
    "aath": 8, "ath": 8, "nau": 9, "das": 10,
    "pandrah": 15, "bees": 20, "pachchis": 25, "pachees": 25, "tees": 30,
}

COMMODITIES = {
    "rice": ["rice", "chawal", "chaawal", "chaval", "tandul", "tandool", "चावल", "चाउर", "भात", "तांदूळ", "तांदुळ", "तांदळ"],
    "wheat": ["wheat", "गेहूं", "गेहूँ", "गेहू", "गहू", "गहूं", "गव्हा", "gehun", "gehu", "gahu"],
}

LOCATION_ALIASES = {
    "Surat": ["surat", "सूरत", "सुरत"],
    "Ballia": ["ballia", "बलिया"],
    "Lucknow": ["lucknow", "लखनऊ", "लखनौ"],
    "Mumbai": ["mumbai", "मुंबई"],
}

# Devanagari forms are used for spoken replies: Hindi/Marathi voices skip Latin words.
GRAIN_NAMES = {
    "rice": {"en": "rice", "hi": "चावल", "bho": "चावल", "mr": "तांदूळ"},
    "wheat": {"en": "wheat", "hi": "गेहूँ", "bho": "गेहूँ", "mr": "गहू"},
}
PLACE_NAMES = {
    "Surat": {"hi": "सूरत", "bho": "सूरत", "mr": "सुरत"},
    "Ballia": {"hi": "बलिया", "bho": "बलिया", "mr": "बलिया"},
    "Lucknow": {"hi": "लखनऊ", "bho": "लखनऊ", "mr": "लखनौ"},
    "Mumbai": {"hi": "मुंबई", "bho": "मुंबई", "mr": "मुंबई"},
}
MEMBER_NAMES = {
    "ramesh": {"hi": "रमेश कुमार", "bho": "रमेश कुमार", "mr": "रमेश कुमार"},
    "sita": {"hi": "सीता देवी", "bho": "सीता देवी", "mr": "सीता देवी"},
}
UNIT_NAMES = {"en": "kilograms", "hi": "किलो", "bho": "किलो", "mr": "किलो"}
JOINERS = {"en": "and", "hi": "और", "bho": "आ", "mr": "आणि"}

BALANCE_TERMS = [
    "remaining", "balance", "left", "how much", "kitna", "kitne",
    "कितना", "कितनी", "कतना", "कतनी", "बाकी", "बचा", "बची",
    "शिल्लक", "उरले", "उरलं", "किती", "काय बाकी", "कितना राशन",
]
HISTORY_TERMS = ["history", "transactions", "record", "इतिहास", "लेखा", "रसीद", "दिखाओ", "दाखवा"]
HELP_TERMS = ["help", "मदद", "सहायता", "काय करू", "क्या करूं"]
COLLECTION_VERBS = [
    "liya", "liyaa", "liye", "le liya", "mila", "mili", "mila hai", "received", "collected", "got", "took", "picked",
    "लिया", "लिए", "लिये", "ले लिया", "मिला", "मिली", "मिले", "मिल गया", "लेले", "लिहले", "मिलल", "लिहनी",
    "घेतला", "घेतली", "घेतले", "मिळाला", "मिळाली", "मिळाले",
]

_UNIT = r"(?:(?:kilograms?|kgs?|kilos?)\b|किलोग्राम|किलोग्रॅम|किग्रा|केजी|किलो)"
_DIGIT_QUANTITY = re.compile(rf"(?<!{WORD})(\d+(?:[.,]\d+)?)(?![.,]?\d)\s*({_UNIT})?")


def _number_word_pattern() -> re.Pattern[str]:
    ones = "|".join(sorted(ENGLISH_ONES, key=len, reverse=True))
    small_ones = "|".join(w for w in sorted(ENGLISH_ONES, key=len, reverse=True) if ENGLISH_ONES[w] < 10)
    tens = "|".join(sorted(ENGLISH_TENS, key=len, reverse=True))
    indic = "|".join(sorted(map(re.escape, INDIC_NUMBER_WORDS), key=len, reverse=True))
    english = rf"(?:(?:{tens})(?:[\s-]+(?:{small_ones}))?|{ones})"
    return re.compile(rf"(?<!{WORD})({english}|{indic})(?!{WORD})(?:\s*({_UNIT}))?")


_NUMBER_WORD = _number_word_pattern()


def _normalise(text: str) -> str:
    text = (text or "").strip().lower()
    text = text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    text = re.sub(r"[\u200b\ufeff]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text


def _word_value(token: str) -> float:
    parts = [part for part in re.split(r"[\s-]+", token) if part]
    if all(part in ENGLISH_ONES or part in ENGLISH_TENS for part in parts):
        return float(sum(ENGLISH_ONES.get(part, 0) + ENGLISH_TENS.get(part, 0) for part in parts))
    return float(INDIC_NUMBER_WORDS[token])


def _quantity_spans(text: str) -> tuple[list[_Span], str]:
    """Find every quantity. Kind is 'unit' (explicit kg), 'digit' or 'word'.

    Numbers followed by a weight unit are the most trustworthy, so when any exist
    unrelated bare numbers (dates, counts) are ignored.
    """
    digits = []
    for match in _DIGIT_QUANTITY.finditer(text):
        try:
            value = float(match.group(1).replace(",", "."))
        except ValueError:
            continue
        digits.append(_Span(match.start(), match.end(), value, bool(match.group(2))))
    words = [
        _Span(match.start(), match.end(), _word_value(match.group(1)), bool(match.group(2)))
        for match in _NUMBER_WORD.finditer(text)
    ]
    with_unit = sorted((s for s in digits + words if s.has_unit), key=lambda s: s.start)
    if with_unit:
        return with_unit, "unit"
    if digits:
        return digits, "digit"
    return words, "word"


def _alias_pattern(alias: str) -> str:
    # Latin aliases need boundaries ("rice" must not match "price"); Devanagari words take suffixes.
    escaped = re.escape(alias)
    return rf"(?<![a-z]){escaped}(?![a-z])" if alias.isascii() else escaped


def _commodity_spans(text: str) -> list[_Span]:
    found = []
    for commodity, aliases in COMMODITIES.items():
        for alias in aliases:
            found.extend(_Span(m.start(), m.end(), commodity) for m in re.finditer(_alias_pattern(alias), text))
    found.sort(key=lambda s: (s.start, -(s.end - s.start)))
    spans: list[_Span] = []
    for span in found:
        if not spans or span.start >= spans[-1].end:
            spans.append(span)
    return spans


def _gap(quantity: _Span, commodity: _Span) -> int:
    if quantity.end <= commodity.start:
        return commodity.start - quantity.end
    if commodity.end <= quantity.start:
        return quantity.start - commodity.end
    return 0


def _pair_items(quantities: list[_Span], commodities: list[_Span]) -> list[tuple[_Span, _Span]]:
    """Pair each quantity with one grain, minimising total distance in the sentence.

    This handles "15 kg rice and 5 kg wheat" and "rice 15 kg, wheat 5 kg" alike and
    never reuses a quantity or a grain. Ties keep the order they were spoken in.
    """
    best: Optional[tuple[int, tuple[int, ...]]] = None
    for order in permutations(range(len(commodities))):
        cost = sum(_gap(quantities[i], commodities[c]) for i, c in enumerate(order))
        if best is None or cost < best[0]:
            best = (cost, order)
    assert best is not None
    return [(quantities[i], commodities[c]) for i, c in enumerate(best[1])]


def _extract_items(text: str) -> tuple[list[dict], str, str]:
    """Return (items, status, quantity_kind).

    status is one of: ok, no_items, need_quantity, need_grain, need_commodity, too_many. Unless it
    is ok, items only carry what was understood and nothing may be drafted from them.
    """
    quantities, kind = _quantity_spans(text)
    commodities = _commodity_spans(text)
    if kind == "word" and not commodities:
        quantities = []
    if not quantities and not commodities:
        return [], "no_items", kind
    if len(quantities) > MAX_ITEMS or len(commodities) > MAX_ITEMS:
        return [], "too_many", kind
    if len(commodities) > len(quantities):
        return [{"commodity": c.value, "quantity": None} for c in commodities], "need_quantity", kind
    if not commodities:
        return [{"commodity": None, "quantity": q.value} for q in quantities], "need_grain", kind
    if len(quantities) > len(commodities):
        return [{"commodity": None, "quantity": q.value} for q in quantities], "need_commodity", kind

    merged: dict[str, float] = {}
    for quantity, commodity in sorted(_pair_items(quantities, commodities), key=lambda p: p[1].start):
        merged[commodity.value] = round(merged.get(commodity.value, 0.0) + float(quantity.value), 3)
    return [{"commodity": name, "quantity": qty} for name, qty in merged.items()], "ok", kind


def _extract_locations(text: str) -> list[str]:
    return [
        location for location, aliases in LOCATION_ALIASES.items()
        if any(re.search(_alias_pattern(alias), text) for alias in aliases)
    ]


def _lang(language: str) -> str:
    return language if language in UNIT_NAMES else "hi"


def grain_label(language: str, commodity: str) -> str:
    return GRAIN_NAMES[commodity][_lang(language)]


def place_label(language: str, location: str) -> str:
    lang = _lang(language)
    return location if lang == "en" else PLACE_NAMES.get(location, {}).get(lang, location)


def member_label(language: str, member_id: str, fallback: str) -> str:
    if _lang(language) == "en":
        return fallback
    return MEMBER_NAMES.get(member_id, {}).get(_lang(language), fallback)


def join_phrases(language: str, parts: list[str]) -> str:
    """Natural list: 'a', 'a and b', 'a, b and c'."""
    if len(parts) <= 1:
        return "".join(parts)
    joiner = JOINERS[_lang(language)]
    return f"{', '.join(parts[:-1])} {joiner} {parts[-1]}"


def describe_items(language: str, items: list[dict]) -> str:
    """Speakable list of every item with its own quantity, in the response language."""
    lang = _lang(language)
    unit = UNIT_NAMES[lang]
    parts = []
    for item in items:
        grain = grain_label(lang, item["commodity"])
        quantity = f"{float(item['quantity']):g}"
        parts.append(f"{quantity} {unit} of {grain}" if lang == "en" else f"{quantity} {unit} {grain}")
    return join_phrases(lang, parts)


_MESSAGES = {
    "en": {
        "balance": "Here is your household's balance. I am showing the official-record balance separately from the balance calculated from family-reported collections.",
        "history": "Here are the latest household records. Official transactions and family-reported entries are shown separately.",
        "help": "You can say: I collected 15 kilos of rice and 5 kilos of wheat in Surat today. Or ask: How much ration is left?",
        "unknown": "I did not understand that yet. You can tell me a quantity and grain, or ask how much is left. Please try one short sentence.",
        "draft": "Please confirm this collection: {items}, collected in {location} by {member}. HISSA will save it only after you confirm. Say yes to confirm or no to cancel.",
        "saved": "Your family-reported collection has been saved. I have compared it with the available demo official record. Any difference is marked for verification, not treated as proof of a problem.",
        "cancel": "No entry was saved. You can try again whenever you are ready.",
        "need_quantity": "I heard {grains}, but I need a clear quantity for each grain. How many kilograms of each did you receive?",
        "need_grain": "I heard a quantity, but not which grain. Was it rice or wheat?",
        "need_commodity": "I heard a quantity, but I could not match every quantity to a grain. Please say each one, for example: 15 kilograms of rice and 5 kilograms of wheat.",
        "bad_quantity": "Please tell me a quantity between 0 and 100 kilograms for each grain.",
        "multi_location": "I heard more than one place. Please tell me the collection for one place at a time.",
    },
    "hi": {
        "balance": "आपके परिवार का राशन विवरण यह है। सरकारी रिकॉर्ड का शेष और परिवार द्वारा बताई गई मात्रा का हिसाब अलग-अलग दिखाया गया है।",
        "history": "परिवार के हाल के रिकॉर्ड यहाँ हैं। सरकारी लेन-देन और परिवार द्वारा बताई गई प्रविष्टियाँ अलग दिखाई गई हैं।",
        "help": "आप कह सकते हैं: मैंने आज सूरत में 15 किलो चावल और 5 किलो गेहूँ लिया है। या पूछ सकते हैं: हमारे परिवार का कितना राशन बाकी है?",
        "unknown": "मुझे यह बात पूरी तरह समझ नहीं आई। आप अनाज और मात्रा बताइए, या पूछिए कि कितना राशन बाकी है। कृपया छोटा वाक्य बोलें।",
        "draft": "कृपया इस राशन प्राप्ति की पुष्टि करें: {member} ने {location} में {items} लिया। हिस्सा इसे तभी सहेजेगा जब आप पुष्टि करेंगे। पुष्टि के लिए हाँ और रद्द करने के लिए नहीं कहें।",
        "saved": "आपकी बताई हुई राशन प्रविष्टि दर्ज हो गई है। मैंने उपलब्ध डेमो सरकारी रिकॉर्ड से इसकी तुलना की है। अंतर होने पर उसे जाँच के लिए दिखाया जाएगा, आरोप के रूप में नहीं।",
        "cancel": "कोई नई प्रविष्टि दर्ज नहीं की गई। आप चाहें तो दोबारा बोल सकते हैं।",
        "need_quantity": "मुझे {grains} समझ आया, लेकिन हर अनाज की मात्रा स्पष्ट चाहिए। हर एक के कितने किलो मिले?",
        "need_grain": "मात्रा समझ आई, लेकिन अनाज स्पष्ट नहीं है। चावल था या गेहूँ?",
        "need_commodity": "मात्रा समझ आई, लेकिन हर मात्रा को अनाज से जोड़ नहीं पाया। कृपया हर एक बताइए, जैसे: 15 किलो चावल और 5 किलो गेहूँ।",
        "bad_quantity": "कृपया हर अनाज के लिए 0 से 100 किलो के बीच की मात्रा बताइए।",
        "multi_location": "मुझे एक से ज़्यादा जगह सुनाई दीं। कृपया एक बार में एक ही जगह की प्राप्ति बताइए।",
    },
    "bho": {
        "balance": "रउरा परिवार के राशन के हिसाब ई बा। सरकारी रिकॉर्ड आ परिवार के बतावल मात्रा अलग-अलग देखावल गइल बा।",
        "history": "परिवार के नया रिकॉर्ड ईहाँ बा। सरकारी लेन-देन आ परिवार के बतावल जानकारी अलग-अलग बा।",
        "help": "रउरा कह सकत बानी: आज सूरत में 15 किलो चावल आ 5 किलो गेहूँ मिलल। या पूछीं: हमार परिवार के कतना राशन बाकी बा?",
        "unknown": "हम ठीक से ना समझ पवनी। अनाज आ मात्रा बताईं, भा पूछीं कि कतना राशन बाकी बा। छोट वाक्य बोल के फेर कोशिश करीं।",
        "draft": "कृपया एह राशन मिलला के पुष्टि करीं: {member} के तरफ से {location} में {items} मिलल। पुष्टि के बाद ही हिस्सा एकरा के सहेजी। पुष्टि खातिर हाँ आ रद्द करे खातिर ना कहीं।",
        "saved": "रउरा बतावल राशन दर्ज हो गइल बा। उपलब्ध डेमो सरकारी रिकॉर्ड से तुलना कइल गइल बा। अंतर के जाँच जरूरी बा; ई अपने-आप गड़बड़ी के सबूत नइखे।",
        "cancel": "कवनो नया जानकारी दर्ज नइखे भइल। रउरा फेर से कोशिश कर सकत बानी।",
        "need_quantity": "हमके {grains} समझ में आइल, बाकिर हर अनाज के मात्रा साफ चाहीं। हर एक के कतना किलो मिलल?",
        "need_grain": "मात्रा समझ में आइल, बाकिर अनाज साफ नइखे। चावल मिलल कि गेहूँ?",
        "need_commodity": "मात्रा समझ में आइल, बाकिर हर मात्रा के अनाज से जोड़ ना पवनी। कृपया हर एक बताईं, जइसे: 15 किलो चावल आ 5 किलो गेहूँ।",
        "bad_quantity": "कृपया हर अनाज खातिर 0 से 100 किलो के बीच के मात्रा बताईं।",
        "multi_location": "हमके एक से जादे जगह सुनाई दिहल। कृपया एक बेर में एके जगह के जानकारी बताईं।",
    },
    "mr": {
        "balance": "तुमच्या कुटुंबाचा रेशनचा तपशील हा आहे. अधिकृत नोंद आणि कुटुंबाने सांगितलेल्या प्रमाणाचा हिशेब वेगळा दाखवला आहे.",
        "history": "कुटुंबाच्या अलीकडील नोंदी येथे आहेत. अधिकृत व्यवहार आणि कुटुंबाने सांगितलेल्या नोंदी वेगळ्या दाखवल्या आहेत.",
        "help": "तुम्ही म्हणू शकता: आज सुरतमध्ये मला 15 किलो तांदूळ आणि 5 किलो गहू मिळाले. किंवा विचारा: आमचे किती रेशन बाकी आहे?",
        "unknown": "मला ते नीट समजले नाही. धान्य आणि प्रमाण सांगा किंवा किती रेशन बाकी आहे ते विचारा. कृपया छोटे वाक्य बोला.",
        "draft": "कृपया या रेशन नोंदीची पुष्टी करा: {member} यांना {location} येथे {items} मिळाले. पुष्टी केल्यानंतरच हिस्सा ती जतन करेल. पुष्टीसाठी हो आणि रद्द करण्यासाठी नाही म्हणा.",
        "saved": "तुम्ही सांगितलेली रेशनची नोंद जतन केली आहे. उपलब्ध डेमो अधिकृत नोंदीशी तुलना केली आहे. फरक असल्यास तो पडताळणीसाठी दाखवला जाईल.",
        "cancel": "नवीन नोंद जतन केलेली नाही. तुम्ही पुन्हा प्रयत्न करू शकता.",
        "need_quantity": "मला {grains} समजले, पण प्रत्येक धान्याचे प्रमाण स्पष्ट हवे. प्रत्येकी किती किलो मिळाले?",
        "need_grain": "प्रमाण समजले, पण धान्य स्पष्ट नाही. तांदूळ की गहू?",
        "need_commodity": "प्रमाण समजले, पण प्रत्येक प्रमाण कोणत्या धान्याचे ते जुळवता आले नाही. कृपया प्रत्येक सांगा, उदाहरणार्थ: 15 किलो तांदूळ आणि 5 किलो गहू.",
        "bad_quantity": "कृपया प्रत्येक धान्यासाठी 0 ते 100 किलोच्या दरम्यानचे प्रमाण सांगा.",
        "multi_location": "मला एकापेक्षा जास्त ठिकाणे ऐकू आली. कृपया एका वेळी एकाच ठिकाणाची नोंद सांगा.",
    },
}


def _localized(lang: str, key: str, **values: object) -> str:
    """Short, plain-language responses; Bhojpuri uses a Hindi-ASR locale fallback."""
    return _MESSAGES[_lang(lang)][key].format(**values)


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

    items, status, kind = _extract_items(text)
    # Check collection phrases first because a sentence can contain both a grain and balance-like words.
    collection_verb = any(term in text for term in COLLECTION_VERBS)
    collection_like = collection_verb or kind == "unit"

    if status == "too_many":
        return VoiceIntent("clarify", _localized(language, "need_commodity"))

    if status == "ok" and collection_like:
        if any(not 0 < item["quantity"] <= MAX_QUANTITY_KG for item in items):
            return VoiceIntent("clarify", _localized(language, "bad_quantity"))
        locations = _extract_locations(text)
        if len(locations) > 1:
            return VoiceIntent("clarify", _localized(language, "multi_location"))
        location = locations[0] if locations else member_location
        draft = {
            "member_id": member_id,
            "member_name": member_name,
            "items": items,
            "location": location,
            "transaction_date": datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat(),
            "source_text": transcript,
            "language": language,
        }
        response = _localized(
            language, "draft",
            items=describe_items(language, items),
            location=place_label(language, location),
            member=member_label(language, member_id, member_name),
        )
        return VoiceIntent("confirm_collection", response, draft)

    if status == "need_grain" and collection_like:
        return VoiceIntent("clarify_commodity", _localized(language, "need_grain"))
    if status == "need_commodity" and collection_like:
        return VoiceIntent("clarify_commodity", _localized(language, "need_commodity"))
    if status == "need_quantity" and collection_like:
        grains = join_phrases(language, [grain_label(language, item["commodity"]) for item in items])
        return VoiceIntent("clarify_quantity", _localized(language, "need_quantity", grains=grains))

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
