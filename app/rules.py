"""Deterministic, transparent speech-to-intent parser.

It is the primary path for anything involving numbers: every quantity is located in the transcript,
paired with its own grain by proximity, and validated. An optional LLM (see ai.py) only helps with open
phrasing, and its numbers are checked against this module before they can reach a confirmation.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from itertools import permutations
from typing import Iterable, Optional

from .langs import PLACE_NAMES

MAX_ITEMS = 5
MAX_QTY = 100
WORD = r"[\w\u0900-\u0C7F]"

_DIGITS = str.maketrans(
    "०१२३४५६७८९૦૧૨૩૪૫૬૭૮૯০১২৩৪৫৬৭৮৯௦௧௨௩௪௫௬௭௮௯౦౧౨౩౪౫౬౭౮౯", "0123456789" * 5
)


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", (text or "").strip().lower())
    text = text.translate(_DIGITS)
    text = re.sub(r"[\u200b-\u200d\ufeff]", "", text)
    return re.sub(r"\s+", " ", text)


def tokens(text: str) -> list[str]:
    return re.findall(WORD + "+", text)


# ───────────────────────────── lexicon ─────────────────────────────
ALIASES = {
    "rice": ["rice", "chawal", "chaawal", "chaval", "tandul", "चावल", "चाउर", "भात", "तांदूळ", "तांदुळ", "तांदळ", "तांदूर", "तांदुल", "तांदूल", "ચોખા", "ભાત", "চাল", "ভাত", "அரிசி", "బియ్యం", "బియ్యము", "బియం", "బియ్య"],
    "wheat": ["wheat", "gehun", "gehu", "gahu", "गेहूं", "गेहूँ", "गेहू", "गहू", "गहूं", "गव्हा", "ઘઉં", "ઘઉ", "গম", "கோதுமை", "గోధుమ", "గోధుమలు"],
    "millet": ["millet", "millets", "jowar", "bajra", "ragi", "coarse grain", "ज्वार", "बाजरा", "रागी", "मोटा अनाज", "ज्वारी", "बाजरी", "भरडधान्य", "બાજરી", "જુવાર", "বাজরা", "கம்பு", "சோளம்", "கேழ்வரகு", "సజ్జ", "జొన్న", "రాగి", "చిరుధాన్య"],
    "sugar": ["sugar", "chini", "cheeni", "चीनी", "शक्कर", "शुगर", "साखर", "ખાંડ", "চিনি", "சர்க்கரை", "சக்கரை", "పంచదార", "చక్కెర"],
    "dal": ["dal", "daal", "pulses", "lentils", "lentil", "दाल", "डाळ", "દાળ", "ডাল", "பருப்பு", "పప్పు"],
}

_KG = (
    r"(?:kilograms?(?![a-z])|kgs?(?![a-z])|kilos?(?![a-z])|किलोग्राम|किलोग्रॅम|किग्रा|केजी|किलो|"
    r"કિલોગ્રામ|કિગ્રા|કેજી|કિલો|কিলোগ্রাম|কিলো|কেজি|கிலோகிராம்|கிலோ|కిలోగ్రాములు|కిలోల|కిలో|కేజీ)"
)
_G = r"(?:grams?(?![a-z])|gms?(?![a-z])|ग्राम|ग्रॅम|ગ્રામ|গ্রাম|கிராம்|గ్రాములు|గ్రాము)"

ENGLISH_ONES = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
ENGLISH_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
INDIC_NUMBERS = {
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "छे": 6, "सात": 7, "आठ": 8, "नौ": 9,
    "दस": 10, "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14, "पंद्रह": 15, "सोलह": 16, "सत्रह": 17, "अठारह": 18,
    "उन्नीस": 19, "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40, "पचास": 50, "साठ": 60, "सत्तर": 70, "अस्सी": 80,
    "नब्बे": 90, "सौ": 100, "डेढ़": 1.5, "डेढ": 1.5, "ढाई": 2.5, "सवा": 1.25, "आधा": 0.5,
    "दोन": 2, "पाच": 5, "सहा": 6, "नऊ": 9, "दहा": 10, "अकरा": 11, "बारा": 12, "तेरा": 13, "चौदा": 14, "पंधरा": 15,
    "सोळा": 16, "सतरा": 17, "अठरा": 18, "एकोणीस": 19, "वीस": 20, "पंचवीस": 25, "चाळीस": 40, "पन्नास": 50, "शंभर": 100,
    "अडीच": 2.5, "अर्धा": 0.5,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhah": 6, "saat": 7, "aath": 8,
    "ath": 8, "nau": 9, "das": 10, "pandrah": 15, "bees": 20, "pachchis": 25, "pachees": 25, "tees": 30,
    # Gujarati
    "એક": 1, "બે": 2, "ત્રણ": 3, "ચાર": 4, "પાંચ": 5, "છ": 6, "સાત": 7, "આઠ": 8, "નવ": 9, "દસ": 10, "અગિયાર": 11, "બાર": 12,
    "તેર": 13, "ચૌદ": 14, "પંદર": 15, "સોળ": 16, "સત્તર": 17, "અઢાર": 18, "ઓગણીસ": 19, "વીસ": 20, "પચીસ": 25, "ત્રીસ": 30,
    "ચાલીસ": 40, "પચાસ": 50, "સાઠ": 60, "સિત્તેર": 70, "એંસી": 80, "નેવું": 90, "સો": 100, "દોઢ": 1.5, "અઢી": 2.5,
    # Bengali
    "এক": 1, "দুই": 2, "দু": 2, "তিন": 3, "চার": 4, "পাঁচ": 5, "ছয়": 6, "সাত": 7, "আট": 8, "আঠ": 8, "নয়": 9, "দশ": 10, "এগারো": 11,
    "বারো": 12, "তেরো": 13, "চৌদ্দ": 14, "পনেরো": 15, "ষোলো": 16, "সতেরো": 17, "আঠারো": 18, "উনিশ": 19, "বিশ": 20, "পঁচিশ": 25,
    "ত্রিশ": 30, "চল্লিশ": 40, "পঞ্চাশ": 50, "ষাট": 60, "সত্তর": 70, "আশি": 80, "নব্বই": 90, "একশ": 100, "দেড়": 1.5, "আড়াই": 2.5,
    # Tamil
    "ஒன்று": 1, "ஒரு": 1, "இரண்டு": 2, "மூன்று": 3, "நான்கு": 4, "ஐந்து": 5, "ஆறு": 6, "ஏழு": 7, "எட்டு": 8, "ஒன்பது": 9, "பத்து": 10,
    "பதினொன்று": 11, "பன்னிரண்டு": 12, "பதிமூன்று": 13, "பதினான்கு": 14, "பதினைந்து": 15, "பதினாறு": 16, "பதினேழு": 17, "பதினெட்டு": 18,
    "பத்தொன்பது": 19, "இருபது": 20, "இருபத்தைந்து": 25, "முப்பது": 30, "நாற்பது": 40, "ஐம்பது": 50, "அறுபது": 60, "எழுபது": 70,
    "எண்பது": 80, "தொண்ணூறு": 90, "நூறு": 100, "ஒன்றரை": 1.5, "இரண்டரை": 2.5,
    # Telugu
    "ఒకటి": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "ఆరు": 6, "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10,
    "పదకొండు": 11, "పన్నెండు": 12, "పదమూడు": 13, "పద్నాలుగు": 14, "పదిహేను": 15, "పదహారు": 16, "పదిహేడు": 17, "పద్దెనిమిది": 18,
    "పంతొమ్మిది": 19, "ఇరవై": 20, "ఇరవై ఐదు": 25, "ముప్పై": 30, "నలభై": 40, "యాభై": 50, "అరవై": 60, "డెబ్బై": 70, "ఎనభై": 80,
    "తొంభై": 90, "వంద": 100, "ఒకటిన్నర": 1.5, "రెండున్నర": 2.5,
}

COLLECTION_VERBS = [
    "liya", "liyaa", "liye", "le liya", "mila", "mili", "mila hai", "received", "collected", "got", "took", "picked", "bought",
    "लिया", "लिए", "लिये", "ले लिया", "मिला", "मिली", "मिले", "मिल गया", "लेले", "लिहले", "मिलल", "लिहनी",
    "घेतला", "घेतली", "घेतले", "घेतलं", "धेतला", "धितला", "मिळाला", "मिळाली", "मिळाले", "मिळालं", "લીધા", "લીધું", "લીધો", "લીધી", "લિધા", "લીધુ", "મળ્યા", "મળ્યું", "મળ્યો",
    "নিয়েছি", "নিয়েছে", "পেয়েছি", "নিলাম", "পেলাম",
    "வாங்கினேன்", "வாங்கினோம்", "வாங்கிட்டேன்", "எடுத்தேன்", "பெற்றேன்", "கிடைத்தது", "తీసుకున్నాను", "తీసుకున్నాం", "తీసుకున్నా", "తిస్కున్నాను", "తీస్కున్నాను", "దొరికింది", "దొరికాయి",
]
BALANCE = [
    "remaining", "balance", "left", "how much", "kitna", "kitne", "कितना", "कितनी", "कतना", "कतनी", "बाकी", "बचा", "बची",
    "शिल्लक", "उरले", "उरलं", "किती", "કેટલું", "બાકી", "কত", "বাকি", "எவ்வளவு", "மீதம்", "ఎంత", "మిగిలి", "can collect", "safe to collect",
]
HISTORY = [
    "history", "transactions", "recent entries", "last entries", "latest entries", "previous", "who collected", "what did", "इतिहास",
    "रिकॉर्ड", "पिछली प्रविष्टि", "पिछले", "रसीद", "किसने", "कोणी", "अलीकडील", "ઇતિહાસ", "ইতিহাস", "வரலாறு", "చరిత్ర",
]
UNDO = [
    "undo", "delete last", "remove last", "delete the last", "remove the last", "cancel last", "delete that", "हटाओ", "हटा दो",
    "हटाईं", "डिलीट", "मिटा दो", "काढून टाका", "काढा", "पिछला रद्द", "પાછલું કાઢી", "કાઢી નાખો", "મુછે", "মুছুন", "মুছে", "அழி", "நீக்கு", "తొలగించు", "తీసివేయి",
]
CORRECTION = [
    "correction", "actually", "change it", "change last", "it was", "i meant", "सुधार", "असल में", "दरअसल", "बदल", "ठीक करो",
    "दुरुस्ती", "खरं तर", "બદલો", "સુધારો", "সংশোধন", "திருத்து", "సరిదిద్దు",
]
PROBLEM = [
    "complain", "complaint", "cheat", "fraud", "less ration", "gave less", "given less", "short weight", "refus*", "denied",
    "not given", "machine", "biometric", "server down", "shop closed", "overcharg*", "bribe", "corrupt", "grievance", "problem",
    "शिकायत", "कम दिया", "कम तौल", "धोखा", "मना कर", "नहीं दिया", "नहीं मिला", "मशीन", "दुकान बंद", "रिश्वत", "तक्रार",
    "कमी दिले", "फसवणूक", "नाकारले", "दिले नाही", "मिळाले नाही", "ફરિયાદ", "ઓછું", "છેતર", "অভিযোগ", "কম দিয়েছে", "ঠকিয়েছে",
    "புகார்", "குறைவாக", "మోసం", "ఫిర్యాదు", "తక్కువ",
]
ENTITLE = [
    "entitle*", "quota", "my share", "monthly share", "how much do we get", "how much we get", "how much should", "हक",
    "हकदार", "कोटा", "कितना मिलता", "कितना मिलना", "कितना राशन मिलता", "किती मिळते", "पात्र", "ક્વોટા", "કોટા", "কোটা", "প্রাপ্য", "உரிமை", "హక్కు", "కోటా",
]
NAV_VERBS = ["open", "show", "go to", "take me", "खोलो", "दिखाओ", "खोलें", "उघडा", "दाखवा", "બતાવો", "ખોલો", "দেখান", "খুলুন", "காட்டு", "చూపించు"]
NAV_VIEWS = {
    "family": ["family", "members", "परिवार", "कुटुंब", "પરિવાર", "পরিবার", "குடும்பம்", "కుటుంబం"],
    "ledger": ["ledger", "entries", "लेजर", "लेखा", "हिशेब", "હિસાબ", "খতিয়ান", "கணக்கு", "ఖాతా"],
    "help": ["help", "helpline", "मदद", "हेल्पलाइन", "मदत", "મદદ", "সহায়তা", "உதவி", "సహాయం"],
    "overview": ["overview", "balance", "ओवरव्यू", "आढावा", "ઝાંખી", "সারসংক্ষেপ", "மேலோட்டம்", "అవలోకనం"],
}
THANKS = ["thank*", "shukriya", "dhanyavad", "धन्यवाद", "शुक्रिया", "आभार", "ધન્યવાદ", "આભાર", "ধন্যবাদ", "நன்றி", "ధన్యవాదాలు"]
GREET = ["hello", "hi", "hey", "namaste", "नमस्ते", "नमस्कार", "प्रणाम", "નમસ્તે", "હેલો", "হ্যালো", "নমস্কার", "வணக்கம்", "హలో", "నమస్కారం"]
HELP = ["help me", "what can you do", "how to use", "मदद करो", "सहायता", "क्या कर सकते", "काय करू शकतो", "ઉપયોગ", "সাহায্য করুন", "உதவி செய்", "సహాయం చేయి"]
YESTERDAY = ["yesterday", "kal", "कल", "काल", "काल्ह", "ગઈકાલે", "ગઈકાલ", "গতকাল", "நேற்று", "నిన్న"]
DAY_BEFORE = ["day before yesterday", "परसों", "परसो", "परवा", "પરમદિવસે", "পরশু", "நேற்று முன்தினம்", "మొన్న"]

YES = [
    "yes", "yeah", "yep", "yup", "ok", "okay", "confirm", "correct", "right", "sure", "save", "haan", "han", "ha", "haa", "ji", "haanji",
    "हाँ", "हां", "हा", "हांजी", "हाँजी", "जी", "ठीक", "ठीक है", "सही", "दर्ज करो", "कर दो", "हो", "होय", "बरं", "ठीक आहे",
    "હા", "હાં", "ઠીક", "સાચું", "হ্যাঁ", "হ্যা", "হাঁ", "ঠিক", "ঠিক আছে", "ஆம்", "ஆமாம்", "சரி", "అవును", "ఔను", "సరే",
]
NO = [
    "no", "nope", "nahi", "nahin", "cancel", "stop", "wrong", "dont", "don't", "नहीं", "नही", "ना", "नाही", "नको", "मत", "रद्द",
    "गलत", "ના", "નહીં", "નથી", "না", "নয়", "இல்லை", "வேண்டாம்", "కాదు", "వద్దు", "లేదు",
]

_EXTRA_PLACES = {
    "Surat": ["surat", "सूरत", "सुरत", "સુરત", "সুরাট", "சூரத்", "సూరత్"],
    "Ahmedabad": ["ahmedabad", "अहमदाबाद", "અમદાવાદ"],
    "Mumbai": ["mumbai", "bombay", "मुंबई", "मुम्बई", "મુંબઈ", "মুম্বই", "மும்பை", "ముంబై"],
    "Pune": ["pune", "पुणे", "પુણે"],
    "Delhi": ["delhi", "new delhi", "दिल्ली", "દિલ્હી", "দিল্লি", "டெல்லி", "ఢిల్లీ"],
    "Lucknow": ["lucknow", "लखनऊ", "लखनौ", "લખનૌ", "লখনউ", "லக்னோ", "లక్నో"],
    "Ballia": ["ballia", "बलिया", "બલિયા", "বালিয়া"],
    "Kolkata": ["kolkata", "calcutta", "कोलकाता", "કોલકાતા", "কলকাতা", "கொல்கத்தா", "కోల్‌కతా"],
    "Chennai": ["chennai", "madras", "चेन्नई", "ચેન્નઈ", "চেন্নাই", "சென்னை", "చెన్నై"],
    "Hyderabad": ["hyderabad", "हैदराबाद", "હૈદરાબાદ", "হায়দরাবাদ", "ஹைதராபாத்", "హైదరాబాద్"],
    "Bengaluru": ["bengaluru", "bangalore", "बेंगलुरु", "बंगलौर", "बेंगळुरू", "બેંગલુરુ", "বেঙ্গালুরু", "பெங்களூரு", "బెంగళూరు"],
    "Patna": ["patna", "पटना", "पाटणा", "પટના", "পাটনা"],
    "Jaipur": ["jaipur", "जयपुर", "जयपूर", "જયપુર"],
    "Thane": ["thane", "ठाणे"], "Nagpur": ["nagpur", "नागपुर", "नागपूर"], "Kanpur": ["kanpur", "कानपुर"],
    "Varanasi": ["varanasi", "banaras", "वाराणसी", "बनारस"], "Gorakhpur": ["gorakhpur", "गोरखपुर"],
    "Indore": ["indore", "इंदौर"], "Bhopal": ["bhopal", "भोपाल"], "Noida": ["noida", "नोएडा"],
    "Gurugram": ["gurugram", "gurgaon", "गुरुग्राम", "गुड़गांव"], "Vadodara": ["vadodara", "baroda", "वडोदरा"],
    "Rajkot": ["rajkot", "राजकोट"], "Nashik": ["nashik", "नाशिक"],
}
PLACE_ALIASES: dict[str, list[str]] = {}
for _p, _names in _EXTRA_PLACES.items():
    PLACE_ALIASES[_p] = sorted({normalise(n) for n in _names} | {normalise(v) for v in PLACE_NAMES.get(_p, {}).values()}, key=len, reverse=True)

_cue_cache: dict[tuple, re.Pattern] = {}


def _cue_regex(cues: Iterable[str]) -> re.Pattern:
    parts = []
    for cue in cues:
        cue = normalise(cue)
        if not cue:
            continue
        if cue.endswith("*"):
            parts.append(r"(?<![a-z])" + re.escape(cue[:-1]))
        elif cue.isascii():
            parts.append(r"(?<![a-z])" + re.escape(cue) + r"(?![a-z])")
        else:
            parts.append(re.escape(cue))
    return re.compile("|".join(parts))


def has_any(text: str, cues: Iterable[str]) -> bool:
    key = tuple(cues)
    pattern = _cue_cache.get(key)
    if pattern is None:
        pattern = _cue_cache[key] = _cue_regex(key)
    return bool(pattern.search(text))


# ───────────────────────────── extraction ─────────────────────────────
@dataclass
class Span:
    start: int
    end: int
    value: object
    has_unit: bool = False
    ascii: bool = False


@dataclass
class Extraction:
    items: list = field(default_factory=list)
    status: str = "none"  # ok, need_qty, need_grain, need_each, too_many, none
    kind: str = "word"
    quantities: list = field(default_factory=list)
    commodities: list = field(default_factory=list)


_DIGIT_RE = re.compile(rf"(?<!{WORD})(\d+(?:[.,]\d+)?)(?![.,]?\d)\s*(?:(?P<kg>{_KG})|(?P<g>{_G}))?")


def _number_word_re() -> re.Pattern:
    ones = "|".join(sorted(ENGLISH_ONES, key=len, reverse=True))
    small = "|".join(w for w in sorted(ENGLISH_ONES, key=len, reverse=True) if ENGLISH_ONES[w] < 10)
    tens = "|".join(sorted(ENGLISH_TENS, key=len, reverse=True))
    indic = "|".join(sorted(map(re.escape, INDIC_NUMBERS), key=len, reverse=True))
    english = rf"(?:(?:{tens})(?:[\s-]+(?:{small}))?|{ones})"
    return re.compile(rf"(?<!{WORD})({english}|{indic})(?!{WORD})(?:\s*(?P<kg>{_KG})|\s*(?P<g>{_G}))?")


_WORD_RE = _number_word_re()


def _word_value(token: str) -> float:
    parts = [p for p in re.split(r"[\s-]+", token) if p]
    if all(p in ENGLISH_ONES or p in ENGLISH_TENS for p in parts):
        return float(sum(ENGLISH_ONES.get(p, 0) + ENGLISH_TENS.get(p, 0) for p in parts))
    return float(INDIC_NUMBERS[token])


def quantity_spans(text: str) -> tuple[list[Span], str]:
    digits: list[Span] = []
    for m in _DIGIT_RE.finditer(text):
        try:
            value = float(m.group(1).replace(",", "."))
        except ValueError:
            continue
        if m.group("g"):
            value /= 1000
        digits.append(Span(m.start(), m.end(), value, bool(m.group("kg") or m.group("g"))))
    words = []
    for m in _WORD_RE.finditer(text):
        has_unit = bool(m.group("kg") or m.group("g"))
        value = _word_value(m.group(1))
        if m.group("g"):
            value /= 1000
        words.append(Span(m.start(), m.end(), value, has_unit, m.group(1).isascii()))
    with_unit = sorted((s for s in digits + words if s.has_unit), key=lambda s: s.start)
    if with_unit:
        return with_unit, "unit"
    if digits:
        return digits, "digit"
    # Without a unit, only non-Latin number words count ("do" or "one" are ordinary words in English).
    return [s for s in words if not s.ascii], "word"


def _alias_re(alias: str) -> str:
    esc = re.escape(alias)
    return rf"(?<![a-z]){esc}(?![a-z])" if alias.isascii() else esc


def commodity_spans(text: str) -> list[Span]:
    found: list[Span] = []
    for commodity, aliases in ALIASES.items():
        for alias in aliases:
            found.extend(Span(m.start(), m.end(), commodity) for m in re.finditer(_alias_re(normalise(alias)), text))
    found.sort(key=lambda s: (s.start, -(s.end - s.start)))
    spans: list[Span] = []
    for span in found:
        if not spans or span.start >= spans[-1].end:
            spans.append(span)
    return spans


def _gap(q: Span, c: Span) -> int:
    if q.end <= c.start:
        return c.start - q.end
    if c.end <= q.start:
        return q.start - c.end
    return 0


def _pair(quantities: list[Span], commodities: list[Span]) -> list[tuple[Span, Span]]:
    """Pair each quantity with one grain, minimising total distance. Never reuses either side."""
    best: Optional[tuple[int, tuple[int, ...]]] = None
    for order in permutations(range(len(commodities))):
        cost = sum(_gap(quantities[i], commodities[c]) for i, c in enumerate(order))
        if best is None or cost < best[0]:
            best = (cost, order)
    return [(quantities[i], commodities[c]) for i, c in enumerate(best[1])]


def extract(text: str) -> Extraction:
    quantities, kind = quantity_spans(text)
    commodities = commodity_spans(text)
    if kind == "word" and not commodities:
        quantities = []
    ex = Extraction(kind=kind, quantities=[float(q.value) for q in quantities], commodities=[c.value for c in commodities])
    if not quantities and not commodities:
        return ex
    if len(quantities) > MAX_ITEMS or len(commodities) > MAX_ITEMS:
        ex.status = "too_many"
        return ex
    if not commodities:
        ex.status = "need_grain"
        ex.items = [{"commodity": None, "quantity": q} for q in ex.quantities]
        return ex
    if not quantities:
        ex.status = "need_qty"
        ex.items = [{"commodity": c, "quantity": None} for c in ex.commodities]
        return ex
    if len(commodities) > len(quantities):
        ex.status = "need_qty"
        ex.items = [{"commodity": c, "quantity": None} for c in ex.commodities]
        return ex
    if len(quantities) > len(commodities):
        ex.status = "need_each"
        ex.items = [{"commodity": None, "quantity": q} for q in ex.quantities]
        return ex
    ex.items = merge_items(
        [{"commodity": c.value, "quantity": float(q.value)} for q, c in sorted(_pair(quantities, commodities), key=lambda p: p[1].start)]
    )
    ex.status = "ok"
    return ex


def merge_items(items: list[dict]) -> list[dict]:
    merged: dict[str, float] = {}
    for item in items:
        merged[item["commodity"]] = round(merged.get(item["commodity"], 0.0) + float(item["quantity"]), 3)
    return [{"commodity": c, "quantity": q} for c, q in merged.items()]


def complete_partial(partial: dict, ex: Extraction) -> Optional[tuple[list[dict], str]]:
    """Fill the blanks of an earlier incomplete answer ("8 kilos" ... "rice") from a follow-up utterance."""
    old = [dict(i) for i in partial.get("items", [])]
    miss_c = sum(1 for i in old if not i.get("commodity"))
    miss_q = sum(1 for i in old if i.get("quantity") is None)
    if not old or (not ex.commodities and not ex.quantities):
        return None
    if len(ex.commodities) > miss_c or len(ex.quantities) > miss_q or (miss_c == 0 and miss_q == 0):
        return None
    new_c, new_q = list(ex.commodities), list(ex.quantities)
    for item in old:
        if not item.get("commodity") and new_c:
            item["commodity"] = new_c.pop(0)
        if item.get("quantity") is None and new_q:
            item["quantity"] = new_q.pop(0)
    if all(i.get("commodity") and i.get("quantity") is not None for i in old):
        return merge_items(old), "ok"
    return old, "need_qty" if any(i.get("quantity") is None for i in old) else "need_grain"


def said_numbers(text: str) -> list[float]:
    """Every number the speaker actually said (digits or number words), for checking model output."""
    values = [float(m.group(1).replace(",", ".")) for m in _DIGIT_RE.finditer(text) if re.fullmatch(r"\d+(?:[.,]\d+)?", m.group(1))]
    values += [_word_value(m.group(1)) for m in _WORD_RE.finditer(text)]
    return values


def said_commodities(text: str) -> set[str]:
    return {c.value for c in commodity_spans(text)}


def has_unlisted_numerals(text: str) -> bool:
    """Gujarati, Bengali, Tamil or Telugu text: spoken number words there are not in our table."""
    return bool(re.search(r"[\u0A80-\u0C7F]", text))


def canonical_place(name: str) -> str:
    folded = normalise(name)
    for place, aliases in PLACE_ALIASES.items():
        if folded in aliases:
            return place
    return re.sub(r"\s+", " ", name.strip())[:40].title()


def extract_locations(text: str, known_places: Iterable[str] = ()) -> list[str]:
    hits: list[tuple[int, str]] = []
    for place, aliases in PLACE_ALIASES.items():
        for alias in aliases:
            m = re.search(_alias_re(alias), text)
            if m:
                hits.append((m.start(), place))
                break
    for known in known_places:
        canon = canonical_place(known)
        if canon in {h[1] for h in hits}:
            continue
        m = re.search(_alias_re(normalise(known)), text)
        if m:
            hits.append((m.start(), canon))
    ordered: list[str] = []
    for _, place in sorted(hits):
        if place not in ordered:
            ordered.append(place)
    return ordered


def extract_date_offset(text: str) -> Optional[int]:
    if has_any(text, DAY_BEFORE):
        return -2
    if has_any(text, YESTERDAY):
        return -1
    return None


def yes_no(text: str) -> Optional[bool]:
    text = normalise(text)
    toks = set(tokens(text))
    padded = f" {' '.join(tokens(text))} "

    def hit(words: list[str]) -> bool:
        return any((f" {normalise(w)} " in padded) if " " in w else normalise(w) in toks for w in words)

    if hit(NO):
        return False
    if hit(YES):
        return True
    return None


# ───────────────────────────── parse ─────────────────────────────
@dataclass
class Parsed:
    intent: str = "unknown"
    items: list = field(default_factory=list)
    status: str = "none"
    location: Optional[str] = None
    date_offset: Optional[int] = None
    category: Optional[str] = None
    topic: Optional[str] = None
    view: Optional[str] = None
    answer: Optional[str] = None
    source: str = "rules"
    multi_loc: bool = False
    confident: bool = False
    on_topic: bool = True
    cmd: Optional[dict] = None


def problem_category(text: str) -> str:
    table = [
        ("short", ["less", "short", "कम", "कमी", "ઓછું", "কম", "குறைவாக", "తక్కువ"]),
        ("refused", ["refus*", "denied", "मना", "नाकारले", "not given", "नहीं दिया", "नहीं मिला"]),
        ("machine", ["machine", "biometric", "server", "मशीन"]),
        ("closed", ["closed", "बंद"]),
        ("overcharge", ["overcharg*", "bribe", "रिश्वत", "extra money", "पैसे"]),
    ]
    for category, cues in table:
        if has_any(text, cues):
            return category
    return "other"


def parse(raw: str, known_places: Iterable[str] = (), faq_match=None) -> Parsed:
    text = normalise(raw)
    p = Parsed()
    if not text:
        return p
    ex = extract(text)
    verb = has_any(text, COLLECTION_VERBS)
    question = has_any(text, BALANCE) or has_any(text, ENTITLE)
    collection_like = (verb or ex.kind == "unit") and not (question and not verb)

    if has_any(text, UNDO) and ex.status != "ok":
        p.intent, p.confident = "undo_last", True
        return p

    if collection_like and ex.status in ("ok", "need_qty", "need_grain", "need_each", "too_many"):
        locations = extract_locations(text, known_places)
        p.location = locations[0] if locations else None
        p.multi_loc = len(locations) > 1
        p.date_offset = extract_date_offset(text)
        p.items, p.status = ex.items, ex.status
        if ex.status == "ok":
            if any(not 0 < i["quantity"] <= MAX_QTY for i in ex.items):
                p.intent, p.status = "clarify", "bad_qty"
            elif p.multi_loc:
                p.intent, p.status = "clarify", "multi_loc"
            else:
                p.intent = "correct_last" if has_any(text, CORRECTION) else "record"
                p.confident = True
        else:
            p.intent = "clarify"
            p.confident = True
        return p

    if has_any(text, PROBLEM):
        p.intent, p.category, p.confident = "problem", problem_category(text), True
    elif has_any(text, ENTITLE):
        p.intent, p.confident = "entitlement", True
    elif has_any(text, BALANCE):
        p.intent, p.confident = "balance", True
    elif has_any(text, HISTORY):
        p.intent, p.confident = "history", True
    elif has_any(text, NAV_VERBS) and any(has_any(text, cues) for cues in NAV_VIEWS.values()):
        p.intent, p.confident = "navigate", True
        p.view = next(v for v, cues in NAV_VIEWS.items() if has_any(text, cues))
    elif faq_match and (topic := faq_match(text)):
        p.intent, p.topic, p.confident = "faq", topic, True
    elif has_any(text, THANKS):
        p.intent, p.confident = "thanks", True
    elif has_any(text, HELP):
        p.intent, p.confident = "help", True
    elif any(t in {normalise(g) for g in GREET if g.isascii()} for t in tokens(text)) or has_any(text, [g for g in GREET if not g.isascii()]):
        p.intent, p.confident = "greet", True
    return p
