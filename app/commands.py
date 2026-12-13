"""Voice commands for the whole app, not just ration entries.

Everything the screen can do can be said: add a family member, switch who is speaking, change language, call the
helpline, send the complaint on WhatsApp, read or share the household code, change the monthly share, clear
entries, change the display, download the ledger. Rules detect these in all supported languages without any AI;
the AI covers phrasing the rules miss, and its output is validated the same way (see ai.to_parsed).

Anything with a real effect (adding a member, calling, sending, clearing, changing the share) becomes a draft the
family must confirm, exactly like a ration entry.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from . import rules
from .langs import MEMBER_LOCAL
from .rules import canonical_place


@dataclass
class Cmd:
    name: str
    data: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"cmd": self.name, **self.data}


# ───────────────────────────── cue tables ─────────────────────────────
ADD_VERBS = [
    "add", "include", "register", "enrol*", "new member", "जोड़", "जोडा", "जोडू", "जोडून", "जोड", "शामिल", "नया सदस्य", "नई सदस्य", "नवीन सदस्य", "नवा सदस्य",
    "ઉમેર", "નવો સભ્ય", "যোগ", "নতুন সদস্য", "சேர்", "புதிய உறுப்பினர்", "చేర్", "కొత్త సభ్య",
    "jodo", "jodna", "jodiye", "jodein", "shamil",  # Hinglish
]
MEMBER_WORDS = [
    "member", "family", "household", "relative", "सदस्य", "परिवार", "कुटुंब", "घर में", "સભ્ય", "પરિવાર", "সদস্য", "পরিবার", "உறுப்பினர்", "குடும்ப", "సభ్య", "కుటుంబ",
    "parivar", "sadasya", "ghar mein", "kutumb",
]
ROLES = {
    "Wife": ["wife", "patni", "biwi", "पत्नी", "पत्नि", "बीवी", "घरवाली", "बायको", "पत्नीला"],
    "Husband": ["husband", "pati", "पति", "नवरा", "घरवाले"],
    "Mother": ["mother", "maa", "mata", "ammi", "mom", "mummy", "माँ", "मां", "माता", "आई", "मम्मी"],
    "Father": ["father", "pita", "pitaji", "abba", "dad", "papa", "पिता", "पिताजी", "पापा", "वडील", "बाबा"],
    "Son": ["son", "beta", "बेटा", "मुलगा", "लड़का"],
    "Daughter": ["daughter", "beti", "बेटी", "मुलगी", "लड़की"],
    "Brother": ["brother", "bhai", "भाई", "भाऊ"],
    "Sister": ["sister", "behen", "bahan", "बहन", "बहिण", "ताई"],
    "Worker": ["worker", "मज़दूर", "मजदूर", "कामगार"],
}
ROLE_WORDS = {w for ws in ROLES.values() for w in ws}

NAME_STOP = set("""
add a an the new member members family household to in into at from called named name is my our please also include join lives live living works
work working who with and for of can you would could will adding person someone relative her his their it this that as she he they register enroll
enrol now again kindly want wanna need like i me we us member's here there new one more another put list note enter make save record keep get bring invite welcome onto on up
naya nayi naye karo kar karna kijiye dijiye kijie dein do mein me ko ka ki ke se ek aur bhi parivar sadasya jodo jodna jodiye jodein shamil mera meri mere hamare hamari kripya naam hai hain
जोड़ो जोड़ें जोड़ जोड़िए जोड़ना जोड़कर दो कर करो करें करना को में मे का की के से नया नई नाम है हैं मेरा मेरी मेरे हमारे हमारी कृपया सदस्य परिवार घर रहता रहती रहते
काम करता करती एक और भी शामिल मुझे चाहता चाहती चाहिए उसका उसकी इनका इनकी ये यह वो वह नाम का
जोडा जोडू जोडून जोडायचा जोडायची ला ना मध्ये मधे चा ची चे नवीन नवा नाव आहे माझा माझी माझे आमच्या सदस्य कुटुंब कुटुंबात घर राहतो राहते करतो करते आणि पण समाविष्ट मला हवा हवी तिचे त्याचे ही हा
""".split()) | ROLE_WORDS
LOCATIVE = {"में", "मे", "मध्ये", "मधे", "पर", "वर", "mein", "me"}

LANG_NAMES = {
    "en": ["english", "अंग्रेज़ी", "अंग्रेजी", "इंग्लिश", "इंग्रजी", "અંગ્રેજી", "ইংরেজি", "ஆங்கிலம்", "ఇంగ్లీష్"],
    "hi": ["hindi", "हिंदी", "हिन्दी", "હિન્દી", "হিন্দি", "இந்தி", "హిందీ"],
    "bho": ["bhojpuri", "भोजपुरी"],
    "mr": ["marathi", "मराठी", "મરાઠી", "মারাঠি", "மராத்தி", "మరాఠీ"],
    "gu": ["gujarati", "गुजराती", "ગુજરાતી", "গুজরাতি", "குஜராத்தி", "గుజరాతీ"],
    "bn": ["bengali", "bangla", "बंगाली", "बांग्ला", "বাংলা", "বাঙালি", "বেঙ্গলি"],
    "ta": ["tamil", "तमिल", "तमिळ", "தமிழ்", "தமிழில்", "তামিল"],
    "te": ["telugu", "तेलुगु", "तेलुगू", "తెలుగు", "తెలుగులో", "তেলুগু"],
}
LANG_CUES = [
    "speak", "talk", "language", "switch", "change", "reply", "answer", "respond", "बोलो", "बोलें", "बोलिए", "बोलिये", "भाषा", "बात करो", "बात कीजिए", "बदलो", "बदलें",
    "बोला", "બોલો", "ભાષા", "ভাষা", "কথা বলুন", "বলুন", "மொழி", "பேசு", "భాష", "మాట్లాడ", " in ", "bolo", "bolna", "baat", "bhasha", "bhaasha",
]

CALL_VERBS = ["call", "phone", "dial", "ring", "कॉल", "फोन", "फ़ोन", "डायल", "कोल", "કોલ", "ફોન", "কল", "ফোন", "அழை", "கால்", "కాల్", "ఫోన్", "बात करा"]
HELPLINE_WORDS = [
    "helpline", "help line", "toll free", "toll-free", "1967", "14457", "ivrs", "complaint number", "हेल्पलाइन", "हेल्प लाइन", "हेल्पलाईन", "शिकायत नंबर", "तक्रार क्रमांक",
    "હેલ્પલાઇન", "হেল্পলাইন", "ஹெல்ப்லைன்", "హెల్ప్‌లైన్", "హెల్ప్లైన్",
]
WHATSAPP = [
    "whatsapp", "whats app", "व्हाट्सएप", "व्हाट्सऐप", "व्हॉट्सऐप", "व्हॉट्सअॅप", "वॉट्सऐप", "वॉट्सएप", "व्हाट्सअप", "વોટ્સએપ", "হোয়াটসঅ্যাপ", "வாட்ஸ்அப்", "వాట్సాప్",
]
CODE_STRONG = [
    "household code", "family code", "join code", "invite code", "invite link", "share code", "share link", "invite", "my code", "the code", "join link",
    "परिवार का कोड", "फैमिली कोड", "जॉइन कोड", "कोड बताओ", "कोड बताइए", "कोड भेज", "आमंत्रण", "कुटुंबाचा कोड", "कोड सांगा", "ફેમિલી કોડ", "ફેમિલી કોડ", "কোড", "கோடு", "కోడ్",
]
SHARE_VERBS = ["share", "send", "भेज", "शेयर", "साझा", "पाठव", "शेअर", "મોકલ", "শেয়ার", "பகிர்", "షేర్"]
SET_VERBS = [
    "set", "change", "update", "make", "increase", "decrease", "reduce", "raise", "lower", "बदलो", "बदल", "सेट", "अपडेट", "कर दो", "करो", "कीजिए", "बढ़ा", "घटा",
    "बदला", "करा", "ठेवा", "કરો", "બદલો", "পরিবর্তন", "மாற்று", "సెట్", "మార్చు",
]
ENT_WORDS = rules.ENTITLE + ["allocation", "limit", "share", "कोटा", "आवंटन", "वाटप"]
RESET_WORDS = ["reset", "start over", "start afresh", "wipe", "रीसेट", "रिसेट", "नए सिरे", "नव्याने", "रीसेट करा", "રીસેટ", "রিসেট", "ரீசெட்", "రీసెట్"]
CLEAR_WORDS = ["clear", "delete all", "remove all", "erase", "साफ़ कर", "साफ कर", "सब हटा", "सभी हटा", "सर्व काढा", "सर्व नोंदी"]
ENTRY_WORDS = ["entries", "entry", "records", "everything", "all data", "प्रविष्टि", "एंट्री", "नोंदी", "रिकॉर्ड", "सब कुछ", "सारा डेटा", "सर्व"]
DOWNLOAD = ["download", "export", "डाउनलोड", "एक्सपोर्ट", "ડાઉનલોડ", "ডাউনলোড", "பதிவிறக்க", "డౌన్‌లోడ్", "डाउनलोड करा"]
DARK = ["dark mode", "dark theme", "night mode", "डार्क", "अंधेरा मोड", "रात का मोड", "ડાર્ક", "ডার্ক", "டார்க்", "డార్క్"]
LIGHT = ["light mode", "light theme", "day mode", "bright mode", "लाइट मोड", "उजाला मोड", "ઉજ્જવળ", "লাইট মোড", "லைட் மோட்", "లైట్ మోడ్"]
SIZE_UP = [
    "bigger text", "larger text", "increase text", "text bigger", "text larger", "bigger font", "larger font", "large text", "big text", "increase the text", "zoom in",
    "बड़े अक्षर", "अक्षर बड़े", "टेक्स्ट बड़ा", "टेक्स्ट बढ़ा", "बड़ा टेक्स्ट", "मोठे अक्षर", "अक्षरे मोठी", "मोठा मजकूर", "મોટા અક્ષર", "বড় অক্ষর", "பெரிய எழுத்து", "పెద్ద అక్షరాలు",
]
SIZE_DOWN = [
    "smaller text", "decrease text", "text smaller", "smaller font", "reduce text", "normal text", "default text", "small text", "zoom out",
    "छोटे अक्षर", "अक्षर छोटे", "टेक्स्ट छोटा", "छोटा टेक्स्ट", "लहान अक्षर", "અક્ષર નાના", "ছোট অক্ষর", "சிறிய எழுத்து", "చిన్న అక్షరాలు",
]
HANDS_FREE = ["hands-free", "hands free", "handsfree", "हैंड्स फ्री", "हैंड्सफ्री", "हँड्स फ्री", "हाथ न लगाएं", "हात न लावता"]
OFF_WORDS = ["off", "disable", "stop", "turn off", "बंद", "बन्द", "बंद करो", "बंद करा", "નહીં", "বন্ধ", "ஆஃப்", "ఆఫ్"]
MUTE = [
    "mute", "be quiet", "be silent", "stop talking", "stop speaking", "silent mode", "don't speak", "do not speak", "voice off", "चुप", "आवाज़ बंद", "आवाज बंद",
    "बोलना बंद", "बोलना बन्द", "आवाज बंद करा", "शांत राहा", "शांत", "અવાજ બંધ", "শব্দ বন্ধ", "ஒலி நிறுத்து", "శబ్దం ఆపు",
]
UNMUTE = [
    "unmute", "speak again", "start talking", "start speaking", "turn on voice", "voice on", "speak to me", "आवाज़ चालू", "आवाज चालू", "आवाज़ शुरू", "बोलना शुरू",
    "आवाज सुरू", "બોલવાનું શરૂ", "শব্দ চালু", "ஒலி ஆன்", "శబ్దం ఆన్",
]
CANCEL_WORDS = ["cancel", "never mind", "nevermind", "forget it", "stop", "रद्द", "रहने दो", "छोड़ो", "छोड़ दो", "नहीं चाहिए", "रहू द्या", "सोडा", "रद्द करा"]


def _has(text: str, cues) -> bool:
    return rules.has_any(text, cues)


def wants_cancel(text: str) -> bool:
    return _has(rules.normalise(text), CANCEL_WORDS)


# ───────────────────────────── member helpers ─────────────────────────────
def member_aliases(member: dict) -> list[str]:
    full = rules.normalise(member["name"])
    out = {full, full.split()[0]}
    for local in MEMBER_LOCAL.get(member.get("id", ""), {}).values():
        local = rules.normalise(local)
        out.update({local, local.split()[0]})
    return sorted((a for a in out if len(a) >= 2), key=len, reverse=True)


def find_member(text: str, members: list[dict]) -> Optional[dict]:
    """The family member named in the text (first mention), matching Latin and the known local spellings."""
    norm = rules.normalise(text)
    best: Optional[tuple[int, dict]] = None
    for m in members:
        for alias in member_aliases(m):
            hit = re.search(rf"(?<![\w\u0900-\u0C7F]){re.escape(alias)}(?![\w\u0900-\u0C7F])", norm)
            if hit and (best is None or hit.start() < best[0]):
                best = (hit.start(), m)
    return best[1] if best else None


def _switch_target(norm: str, members: list[dict]) -> Optional[dict]:
    for m in members:
        for alias in member_aliases(m):
            a = re.escape(alias)
            patterns = [
                rf"(?:i am|i'm|im|this is|speak as|speaking as|switch to|switch user to|change speaker to|change user to|log in as|login as|continue as)\s+(?:now\s+)?{a}\b",
                rf"\b{a}\s+(?:here|speaking|is speaking)\b",
                rf"(?:मैं|मै)\s+{a}\s*(?:हूँ|हूं|हु|बोल)", rf"{a}\s+(?:बोल रहा|बोल रही|बोल रहे|बोलत आहे|बोलते आहे|बोलतोय|बोलतेय)",
                rf"(?:स्पीकर|बोलने वाला|बोलणारा)\s+{a}", rf"{a}\s+(?:पर|में|वर)?\s*(?:बदलो|बदलें|स्विच|बदला)",
                rf"(?:मी)\s+{a}\s+(?:आहे|बोलत)",
            ]
            if any(re.search(p, norm) for p in patterns):
                return m
    return None


def _alpha(tok: str) -> bool:
    return not any(ch.isdigit() for ch in tok) and tok not in NAME_STOP


def _locate(norm: str, toks: list[str]) -> tuple[Optional[str], set[str]]:
    """Place named in the text and the tokens that belong to it."""
    locs = rules.extract_locations(norm)
    if locs:
        gone = {w for a in rules.PLACE_ALIASES.get(locs[0], []) for w in a.split()}
        return locs[0], gone
    for i, tok in enumerate(toks):
        if tok in ("in", "at", "from") and i + 1 < len(toks) and _alpha(toks[i + 1]):
            return canonical_place(toks[i + 1]), {toks[i + 1]}
        if tok in LOCATIVE and i > 0 and _alpha(toks[i - 1]):
            return canonical_place(toks[i - 1]), {toks[i - 1]}
    return None, set()


def name_and_place(text: str) -> tuple[Optional[str], Optional[str]]:
    """Pick "NAME ... in PLACE" out of a sentence by removing command words; confirmation catches any slip."""
    norm = rules.normalise(text)
    toks = rules.tokens(norm)
    place, gone = _locate(norm, toks)
    name_toks = [t for t in toks if _alpha(t) and t not in gone and t != "in"][:2]
    name = " ".join(name_toks).strip()
    if name.isascii():
        name = name.title()
    return (name or None), place


def answer_name(text: str) -> Optional[str]:
    norm = rules.normalise(text)
    toks = [t for t in rules.tokens(norm) if _alpha(t)][:3]
    name = " ".join(toks).strip()
    if not name:
        return None
    return name.title() if name.isascii() else name


def answer_place(text: str) -> Optional[str]:
    norm = rules.normalise(text)
    toks = rules.tokens(norm)
    place, _ = _locate(norm, toks)
    if place:
        return place
    words = [t for t in toks if _alpha(t) and t not in ("in", "at", "from")][:2]
    return canonical_place(" ".join(words)) if words else None


def role_of(norm: str) -> str:
    for role, words in ROLES.items():
        if _has(norm, words):
            return role
    return "Member"


def language_of(norm: str) -> Optional[str]:
    # Longest names first, and "bhojpuri" before "hindi" so a mixed mention picks the specific one.
    for code in ("bho", "mr", "gu", "bn", "ta", "te", "en", "hi"):
        if _has(norm, LANG_NAMES[code]):
            return code
    return None


# ───────────────────────────── detection ─────────────────────────────
def detect(text: str, members: list[dict]) -> Optional[Cmd]:
    """Recognise an app command. Returns None for ordinary ration talk so the normal parser handles it."""
    norm = rules.normalise(text)
    if not norm:
        return None
    ex = rules.extract(norm)
    collecting = ex.status == "ok" and ex.kind == "unit"

    if _has(norm, CALL_VERBS) and _has(norm, HELPLINE_WORDS) and not collecting:
        return Cmd("call", {"number": "14457" if _has(norm, ["14457", "ivrs"]) else "1967"})
    if _has(norm, CODE_STRONG) and not collecting and not _has(norm, WHATSAPP + CALL_VERBS):
        return Cmd("code", {"share": _has(norm, SHARE_VERBS)})
    if _has(norm, WHATSAPP) and not collecting:
        return Cmd("whatsapp")
    if _has(norm, ADD_VERBS) and (_has(norm, MEMBER_WORDS) or _has(norm, list(ROLE_WORDS))) and not collecting:
        name, place = name_and_place(norm)
        return Cmd("add_member", {"name": name, "location": place, "role": role_of(norm)})
    if _has(norm, SET_VERBS) and _has(norm, ENT_WORDS) and ex.status == "ok" and ex.items:
        values = {i["commodity"]: i["quantity"] for i in ex.items if 0 <= i["quantity"] <= 200}
        return Cmd("entitlement", {"values": values})  # empty when out of range: the dialog asks again
    if not collecting:
        lang = language_of(norm)
        if lang and _has(norm, LANG_CUES):
            return Cmd("language", {"language": lang})
        if (_has(norm, RESET_WORDS) and not _has(norm, ["undo"])) or (_has(norm, CLEAR_WORDS) and _has(norm, ENTRY_WORDS)):
            return Cmd("reset")
        if _has(norm, DOWNLOAD) and not ex.commodities:
            return Cmd("download")
        setting = _setting(norm)
        if setting:
            return Cmd("setting", {"setting": setting})
        target = _switch_target(norm, members)
        if target:
            return Cmd("switch", {"member_id": target["id"]})
    return None


def _setting(norm: str) -> Optional[dict]:
    if _has(norm, DARK):
        return {"theme": "dark"}
    if _has(norm, LIGHT):
        return {"theme": "light"}
    if _has(norm, SIZE_UP):
        return {"ts": "up"}
    if _has(norm, SIZE_DOWN):
        return {"ts": "down"}
    if _has(norm, HANDS_FREE):
        return {"hf": not _has(norm, OFF_WORDS)}
    if _has(norm, UNMUTE):
        return {"voice": "natural"}
    if _has(norm, MUTE):
        return {"voice": "off"}
    return None


# ───────────────────────────── messages ─────────────────────────────
CM: dict[str, dict[str, str]] = {
    "en": {
        "ask_name": "What is the name of the new family member?",
        "ask_place": "Where does {name} live or work?",
        "draft_add": "Add {name}, {place}, to the family? Say yes to confirm, or no to cancel.",
        "added": "{name} has been added to the family. You can now choose them as the speaker.",
        "full": "The family already has the maximum of {n} members.",
        "switched": "Okay, now speaking as {name}.",
        "no_member": "I could not find a family member called {name}. Say add a member to add one.",
        "lang_set": "Okay, I will speak {language} from now on.",
        "draft_call": "Call the free helpline {number} now? Say yes to call, or no to cancel.",
        "calling": "Calling {number} now. Please keep your receipt ready.",
        "draft_wa": "Send your complaint summary to the helpline on WhatsApp? Say yes to open WhatsApp, or no to cancel.",
        "wa_open": "Opening WhatsApp with your complaint summary.",
        "code_is": "Your household code is {code}. Family members can join with this code.",
        "share_open": "Sharing your household link now.",
        "draft_ent": "Change the monthly share to {items}? Say yes to confirm, or no to cancel.",
        "ent_done": "Done. The monthly share is now {items}.",
        "ent_bad": "Which grain, and how many kilograms? For example: rice quota 30 kilograms.",
        "draft_reset": "Clear all entries your family made in this session? The shop's simulated records stay. Say yes to confirm, or no to cancel.",
        "reset_done": "Done. Your entries are cleared.",
        "ui_done": "Done.",
        "download": "Downloading your ledger as a spreadsheet.",
        "cancelled": "Okay, cancelled. Nothing was changed.",
        "caps": "I can do everything by voice. Say: I collected 15 kilos of rice. Ask how much is left. Say add a member, call the helpline, undo, switch to Sita, speak in Marathi, set rice quota to 30, show the family, or download my ledger. You can also ask me anything.",
        "w_help": "Say: try the demo, create a household, or join with a code.",
        "w_demo": "Opening the demo family.",
        "w_ask_name": "What should we call your household?",
        "w_ask_worker": "Who is the worker, and where do they work? For example: Ramesh in Surat.",
        "w_ask_home": "Who stays at home, and where? For example: Sita in Ballia. Say skip if no one.",
        "w_ask_card": "Is your ration card Priority, 5 kilograms per person, or Antyodaya, 35 kilograms per household?",
        "w_ask_persons": "How many people are in the household?",
        "w_draft": "Create the household {name} with {count} members? Say yes to create, or no to cancel.",
        "w_created": "Your household {name} is ready. The code is {code}. Share it so your family can join.",
        "w_retry": "Sorry, I did not catch that. Please say it again.",
        "w_join_ask": "Please say or type the household code.",
    },
    "hi": {
        "ask_name": "नए सदस्य का नाम क्या है?",
        "ask_place": "{name} कहाँ रहते या काम करते हैं?",
        "draft_add": "{name}, {place}, को परिवार में जोड़ें? पक्का करने के लिए हाँ बोलिए, रद्द करने के लिए नहीं।",
        "added": "{name} को परिवार में जोड़ दिया गया। अब आप इन्हें बोलने वाले के रूप में चुन सकते हैं।",
        "full": "परिवार में पहले से अधिकतम {n} सदस्य हैं।",
        "switched": "ठीक है, अब {name} बोल रहे हैं।",
        "no_member": "मुझे {name} नाम का कोई सदस्य नहीं मिला। सदस्य जोड़ने के लिए बोलिए, सदस्य जोड़ो।",
        "lang_set": "ठीक है, अब {language} में बात करते हैं।",
        "draft_call": "मुफ़्त हेल्पलाइन {number} पर अभी कॉल करें? कॉल के लिए हाँ बोलिए, रद्द करने के लिए नहीं।",
        "calling": "{number} पर कॉल शुरू हो रही है। अपनी रसीद पास रखिए।",
        "draft_wa": "अपनी शिकायत का सारांश व्हाट्सऐप पर हेल्पलाइन को भेजें? खोलने के लिए हाँ बोलिए, रद्द करने के लिए नहीं।",
        "wa_open": "आपकी शिकायत के सारांश के साथ व्हाट्सऐप खुल रहा है।",
        "code_is": "आपके परिवार का कोड {code} है। इस कोड से परिवार के लोग जुड़ सकते हैं।",
        "share_open": "आपके परिवार का जुड़ने वाला लिंक साझा किया जा रहा है।",
        "draft_ent": "मासिक हिस्सा {items} करें? पक्का करने के लिए हाँ बोलिए, रद्द करने के लिए नहीं।",
        "ent_done": "हो गया। अब मासिक हिस्सा {items} है।",
        "ent_bad": "कौन सा अनाज और कितने किलो? जैसे: चावल का कोटा 30 किलो।",
        "draft_reset": "इस सत्र में परिवार की सभी प्रविष्टियाँ हटाएँ? दुकान के नकली रिकॉर्ड रहेंगे। पक्का करने के लिए हाँ बोलिए।",
        "reset_done": "हो गया। आपकी प्रविष्टियाँ साफ़ कर दी गईं।",
        "ui_done": "हो गया।",
        "download": "आपका लेखा-जोखा स्प्रेडशीट के रूप में डाउनलोड हो रहा है।",
        "cancelled": "ठीक है, रद्द कर दिया। कुछ नहीं बदला।",
        "caps": "मैं सब कुछ आवाज़ से कर सकता हूँ। बोलिए: मैंने 15 किलो चावल लिया। पूछिए कितना बाकी है। या बोलिए: सदस्य जोड़ो, हेल्पलाइन पर कॉल करो, पिछला हटाओ, सीता बनकर बोलो, मराठी में बोलो, चावल का कोटा 30 करो, परिवार दिखाओ, या लेखा-जोखा डाउनलोड करो। आप कुछ भी पूछ सकते हैं।",
        "w_help": "बोलिए: डेमो आज़माओ, परिवार बनाओ, या कोड से जुड़ो।",
        "w_demo": "डेमो परिवार खोल रहे हैं।",
        "w_ask_name": "आपके परिवार का नाम क्या रखें?",
        "w_ask_worker": "काम करने वाला सदस्य कौन है और कहाँ काम करता है? जैसे: रमेश सूरत में।",
        "w_ask_home": "घर पर कौन रहता है और कहाँ? जैसे: सीता बलिया में। कोई नहीं तो बोलिए, छोड़ो।",
        "w_ask_card": "आपका राशन कार्ड प्राथमिकता वाला है, प्रति व्यक्ति 5 किलो, या अंत्योदय, प्रति परिवार 35 किलो?",
        "w_ask_persons": "परिवार में कितने लोग हैं?",
        "w_draft": "{name} परिवार {count} सदस्यों के साथ बनाएँ? बनाने के लिए हाँ बोलिए, रद्द करने के लिए नहीं।",
        "w_created": "आपका परिवार {name} तैयार है। कोड है {code}। इसे साझा करें ताकि परिवार जुड़ सके।",
        "w_retry": "माफ़ कीजिए, समझ नहीं आया। कृपया फिर से बोलिए।",
        "w_join_ask": "कृपया परिवार का कोड बोलिए या लिखिए।",
    },
    "mr": {
        "ask_name": "नवीन सदस्याचे नाव काय आहे?",
        "ask_place": "{name} कुठे राहतात किंवा काम करतात?",
        "draft_add": "{name}, {place}, यांना कुटुंबात जोडायचे? पक्के करण्यासाठी हो म्हणा, रद्द करण्यासाठी नाही.",
        "added": "{name} यांना कुटुंबात जोडले. आता तुम्ही त्यांना बोलणारे म्हणून निवडू शकता.",
        "full": "कुटुंबात आधीच जास्तीत जास्त {n} सदस्य आहेत.",
        "switched": "ठीक आहे, आता {name} बोलत आहेत.",
        "no_member": "मला {name} नावाचा सदस्य सापडला नाही. सदस्य जोडण्यासाठी म्हणा, सदस्य जोडा.",
        "lang_set": "ठीक आहे, आता {language} मध्ये बोलूया.",
        "draft_call": "मोफत हेल्पलाइन {number} वर आत्ता कॉल करायचा? कॉलसाठी हो म्हणा, रद्द करण्यासाठी नाही.",
        "calling": "{number} वर कॉल सुरू होत आहे. तुमची पावती जवळ ठेवा.",
        "draft_wa": "तुमच्या तक्रारीचा सारांश व्हॉट्सअॅपवर हेल्पलाइनला पाठवायचा? उघडण्यासाठी हो म्हणा, रद्द करण्यासाठी नाही.",
        "wa_open": "तुमच्या तक्रारीच्या सारांशासह व्हॉट्सअॅप उघडत आहे.",
        "code_is": "तुमच्या कुटुंबाचा कोड {code} आहे. या कोडने कुटुंबातील लोक जोडले जाऊ शकतात.",
        "share_open": "तुमच्या कुटुंबाची जोडणी लिंक शेअर होत आहे.",
        "draft_ent": "मासिक हिस्सा {items} करायचा? पक्के करण्यासाठी हो म्हणा, रद्द करण्यासाठी नाही.",
        "ent_done": "झाले. आता मासिक हिस्सा {items} आहे.",
        "ent_bad": "कोणते धान्य आणि किती किलो? उदाहरणार्थ: तांदळाचा कोटा 30 किलो.",
        "draft_reset": "या सत्रातील कुटुंबाच्या सर्व नोंदी काढायच्या? दुकानाच्या नमुना नोंदी राहतील. पक्के करण्यासाठी हो म्हणा.",
        "reset_done": "झाले. तुमच्या नोंदी साफ केल्या.",
        "ui_done": "झाले.",
        "download": "तुमचा हिशेब स्प्रेडशीट म्हणून डाउनलोड होत आहे.",
        "cancelled": "ठीक आहे, रद्द केले. काहीही बदलले नाही.",
        "caps": "मी सर्व काही आवाजाने करू शकतो. म्हणा: मी 15 किलो तांदूळ घेतला. किती शिल्लक आहे ते विचारा. किंवा म्हणा: सदस्य जोडा, हेल्पलाइनला कॉल करा, मागची नोंद काढा, सीता म्हणून बोला, इंग्रजीत बोला, तांदळाचा कोटा 30 करा, कुटुंब दाखवा, किंवा हिशेब डाउनलोड करा. तुम्ही मला काहीही विचारू शकता.",
        "w_help": "म्हणा: डेमो वापरून पहा, कुटुंब तयार करा, किंवा कोडने जोडा.",
        "w_demo": "डेमो कुटुंब उघडत आहे.",
        "w_ask_name": "तुमच्या कुटुंबाचे नाव काय ठेवायचे?",
        "w_ask_worker": "काम करणारा सदस्य कोण आणि तो कुठे काम करतो? उदाहरणार्थ: रमेश सुरतमध्ये.",
        "w_ask_home": "घरी कोण राहते आणि कुठे? उदाहरणार्थ: सीता बलियामध्ये. कोणी नसेल तर म्हणा, सोडा.",
        "w_ask_card": "तुमचे रेशन कार्ड प्राधान्य, दर माणशी 5 किलो, की अंत्योदय, दर कुटुंब 35 किलो?",
        "w_ask_persons": "कुटुंबात किती माणसे आहेत?",
        "w_draft": "{name} कुटुंब {count} सदस्यांसह तयार करायचे? तयार करण्यासाठी हो म्हणा, रद्द करण्यासाठी नाही.",
        "w_created": "तुमचे कुटुंब {name} तयार आहे. कोड आहे {code}. कुटुंब जोडले जावे म्हणून तो शेअर करा.",
        "w_retry": "क्षमा करा, समजले नाही. कृपया पुन्हा सांगा.",
        "w_join_ask": "कृपया कुटुंबाचा कोड सांगा किंवा लिहा.",
    },
    "gu": {
        "ask_name": "નવા સભ્યનું નામ શું છે?",
        "ask_place": "{name} ક્યાં રહે છે અથવા કામ કરે છે?",
        "draft_add": "{name}, {place}, ને પરિવારમાં ઉમેરીએ? પાક્કું કરવા હા કહો, રદ કરવા ના કહો.",
        "added": "{name} ને પરિવારમાં ઉમેરવામાં આવ્યા. હવે તમે તેમને બોલનાર તરીકે પસંદ કરી શકો છો.",
        "full": "પરિવારમાં પહેલેથી વધુમાં વધુ {n} સભ્યો છે.",
        "switched": "ઠીક છે, હવે {name} બોલી રહ્યા છે.",
        "no_member": "મને {name} નામનો સભ્ય મળ્યો નથી. સભ્ય ઉમેરવા કહો, સભ્ય ઉમેરો.",
        "lang_set": "ઠીક છે, હવે {language} માં વાત કરીએ.",
        "draft_call": "મફત હેલ્પલાઇન {number} પર હમણાં કૉલ કરીએ? કૉલ કરવા હા કહો, રદ કરવા ના કહો.",
        "calling": "{number} પર કૉલ શરૂ થઈ રહ્યો છે. તમારી રસીદ તૈયાર રાખો.",
        "draft_wa": "તમારી ફરિયાદનો સારાંશ વોટ્સએપ પર હેલ્પલાઇનને મોકલીએ? ખોલવા હા કહો, રદ કરવા ના કહો.",
        "wa_open": "તમારી ફરિયાદના સારાંશ સાથે વોટ્સએપ ખુલી રહ્યું છે.",
        "code_is": "તમારા પરિવારનો કોડ {code} છે. આ કોડથી પરિવારના લોકો જોડાઈ શકે છે.",
        "share_open": "તમારા પરિવારની જોડાવાની લિંક શેર થઈ રહી છે.",
        "draft_ent": "માસિક હિસ્સો {items} કરીએ? પાક્કું કરવા હા કહો, રદ કરવા ના કહો.",
        "ent_done": "થઈ ગયું. હવે માસિક હિસ્સો {items} છે.",
        "ent_bad": "કયું અનાજ અને કેટલા કિલો? જેમ કે: ચોખાનો ક્વોટા 30 કિલો.",
        "draft_reset": "આ સત્રમાં પરિવારની બધી નોંધો કાઢી નાખીએ? દુકાનના નમૂના રેકોર્ડ રહેશે. પાક્કું કરવા હા કહો.",
        "reset_done": "થઈ ગયું. તમારી નોંધો સાફ થઈ ગઈ.",
        "ui_done": "થઈ ગયું.",
        "download": "તમારો હિસાબ સ્પ્રેડશીટ તરીકે ડાઉનલોડ થઈ રહ્યો છે.",
        "cancelled": "ઠીક છે, રદ કર્યું. કંઈ બદલાયું નથી.",
        "caps": "હું બધું અવાજથી કરી શકું છું. કહો: મેં 15 કિલો ચોખા લીધા. પૂછો કેટલું બાકી છે. અથવા કહો: સભ્ય ઉમેરો, હેલ્પલાઇન પર કૉલ કરો, છેલ્લું કાઢી નાખો, અંગ્રેજીમાં બોલો, કુટુંબ બતાવો, અથવા હિસાબ ડાઉનલોડ કરો. તમે મને કંઈ પણ પૂછી શકો છો.",
        "w_help": "કહો: ડેમો અજમાવો, પરિવાર બનાવો, અથવા કોડથી જોડાઓ.",
        "w_demo": "ડેમો પરિવાર ખોલી રહ્યા છીએ.",
        "w_ask_name": "તમારા પરિવારનું નામ શું રાખીએ?",
        "w_ask_worker": "કામ કરનાર સભ્ય કોણ છે અને ક્યાં કામ કરે છે? જેમ કે: રમેશ સુરતમાં.",
        "w_ask_home": "ઘરે કોણ રહે છે અને ક્યાં? જેમ કે: સીતા બલિયામાં. કોઈ ન હોય તો કહો, છોડો.",
        "w_ask_card": "તમારું રેશન કાર્ડ પ્રાથમિકતા, વ્યક્તિ દીઠ 5 કિલો, કે અંત્યોદય, પરિવાર દીઠ 35 કિલો?",
        "w_ask_persons": "પરિવારમાં કેટલા લોકો છે?",
        "w_draft": "{name} પરિવાર {count} સભ્યો સાથે બનાવીએ? બનાવવા હા કહો, રદ કરવા ના કહો.",
        "w_created": "તમારો પરિવાર {name} તૈયાર છે. કોડ છે {code}. તેને શેર કરો જેથી પરિવાર જોડાઈ શકે.",
        "w_retry": "માફ કરશો, સમજાયું નહીં. કૃપા કરીને ફરી કહો.",
        "w_join_ask": "કૃપા કરીને પરિવારનો કોડ કહો અથવા લખો.",
    },
    "bn": {
        "ask_name": "নতুন সদস্যের নাম কী?",
        "ask_place": "{name} কোথায় থাকেন বা কাজ করেন?",
        "draft_add": "{name}, {place}, কে পরিবারে যোগ করব? নিশ্চিত করতে হ্যাঁ বলুন, বাতিল করতে না বলুন।",
        "added": "{name} কে পরিবারে যোগ করা হয়েছে। এখন আপনি তাঁকে বক্তা হিসেবে বেছে নিতে পারেন।",
        "full": "পরিবারে আগে থেকেই সর্বোচ্চ {n} জন সদস্য আছেন।",
        "switched": "ঠিক আছে, এখন {name} বলছেন।",
        "no_member": "{name} নামে কোনো সদস্য খুঁজে পাইনি। সদস্য যোগ করতে বলুন, সদস্য যোগ করো।",
        "lang_set": "ঠিক আছে, এখন {language} ভাষায় কথা বলি।",
        "draft_call": "বিনামূল্যের হেল্পলাইন {number} এ এখন ফোন করব? ফোন করতে হ্যাঁ বলুন, বাতিল করতে না বলুন।",
        "calling": "{number} এ ফোন শুরু হচ্ছে। আপনার রসিদ হাতের কাছে রাখুন।",
        "draft_wa": "আপনার অভিযোগের সারাংশ হোয়াটসঅ্যাপে হেল্পলাইনে পাঠাব? খুলতে হ্যাঁ বলুন, বাতিল করতে না বলুন।",
        "wa_open": "আপনার অভিযোগের সারাংশ সহ হোয়াটসঅ্যাপ খুলছে।",
        "code_is": "আপনার পরিবারের কোড {code}। এই কোড দিয়ে পরিবারের সদস্যরা যোগ দিতে পারেন।",
        "share_open": "আপনার পরিবারের যোগদানের লিঙ্ক শেয়ার হচ্ছে।",
        "draft_ent": "মাসিক অংশ {items} করব? নিশ্চিত করতে হ্যাঁ বলুন, বাতিল করতে না বলুন।",
        "ent_done": "হয়ে গেছে। এখন মাসিক অংশ {items}।",
        "ent_bad": "কোন শস্য আর কত কেজি? যেমন: চালের কোটা ৩০ কেজি।",
        "draft_reset": "এই সেশনে পরিবারের সব এন্ট্রি মুছব? দোকানের নমুনা রেকর্ড থাকবে। নিশ্চিত করতে হ্যাঁ বলুন।",
        "reset_done": "হয়ে গেছে। আপনার এন্ট্রি মুছে ফেলা হয়েছে।",
        "ui_done": "হয়ে গেছে।",
        "download": "আপনার খতিয়ান স্প্রেডশিট হিসেবে ডাউনলোড হচ্ছে।",
        "cancelled": "ঠিক আছে, বাতিল করা হয়েছে। কিছু বদলায়নি।",
        "caps": "আমি সবকিছু কণ্ঠস্বরে করতে পারি। বলুন: আমি ১৫ কেজি চাল নিয়েছি। জিজ্ঞাসা করুন কত বাকি। অথবা বলুন: সদস্য যোগ করো, হেল্পলাইনে ফোন করো, শেষটা মুছো, ইংরেজিতে বলো, পরিবার দেখাও, বা খতিয়ান ডাউনলোড করো। আপনি আমাকে যেকোনো কিছু জিজ্ঞাসা করতে পারেন।",
        "w_help": "বলুন: ডেমো দেখাও, পরিবার তৈরি করো, বা কোড দিয়ে যোগ দাও।",
        "w_demo": "ডেমো পরিবার খুলছি।",
        "w_ask_name": "আপনার পরিবারের নাম কী রাখব?",
        "w_ask_worker": "কর্মী সদস্য কে এবং কোথায় কাজ করেন? যেমন: রমেশ সুরাটে।",
        "w_ask_home": "বাড়িতে কে থাকেন এবং কোথায়? যেমন: সীতা বালিয়ায়। কেউ না থাকলে বলুন, বাদ দাও।",
        "w_ask_card": "আপনার রেশন কার্ড কি অগ্রাধিকার, জনপ্রতি ৫ কেজি, নাকি অন্ত্যোদয়, পরিবার প্রতি ৩৫ কেজি?",
        "w_ask_persons": "পরিবারে কতজন আছেন?",
        "w_draft": "{name} পরিবার {count} জন সদস্য নিয়ে তৈরি করব? তৈরি করতে হ্যাঁ বলুন, বাতিল করতে না বলুন।",
        "w_created": "আপনার পরিবার {name} তৈরি। কোড হলো {code}। এটি শেয়ার করুন যাতে পরিবার যোগ দিতে পারে।",
        "w_retry": "দুঃখিত, বুঝতে পারিনি। অনুগ্রহ করে আবার বলুন।",
        "w_join_ask": "অনুগ্রহ করে পরিবারের কোড বলুন বা লিখুন।",
    },
    "ta": {
        "ask_name": "புதிய உறுப்பினரின் பெயர் என்ன?",
        "ask_place": "{name} எங்கே வசிக்கிறார் அல்லது வேலை செய்கிறார்?",
        "draft_add": "{name}, {place}, ஐ குடும்பத்தில் சேர்க்கவா? உறுதிப்படுத்த ஆம் என்றும், ரத்து செய்ய இல்லை என்றும் சொல்லுங்கள்.",
        "added": "{name} குடும்பத்தில் சேர்க்கப்பட்டார். இப்போது அவரைப் பேசுபவராகத் தேர்ந்தெடுக்கலாம்.",
        "full": "குடும்பத்தில் ஏற்கனவே அதிகபட்சம் {n} உறுப்பினர்கள் உள்ளனர்.",
        "switched": "சரி, இப்போது {name} பேசுகிறார்.",
        "no_member": "{name} என்ற உறுப்பினர் கிடைக்கவில்லை. உறுப்பினரைச் சேர்க்க, உறுப்பினர் சேர் என்று சொல்லுங்கள்.",
        "lang_set": "சரி, இனி {language} மொழியில் பேசுவோம்.",
        "draft_call": "இலவச உதவி எண் {number} க்கு இப்போது அழைக்கவா? அழைக்க ஆம் என்றும், ரத்து செய்ய இல்லை என்றும் சொல்லுங்கள்.",
        "calling": "{number} க்கு அழைப்பு தொடங்குகிறது. உங்கள் ரசீதை அருகில் வைத்திருங்கள்.",
        "draft_wa": "உங்கள் புகார் சுருக்கத்தை வாட்ஸ்அப்பில் உதவி எண்ணுக்கு அனுப்பவா? திறக்க ஆம் என்றும், ரத்து செய்ய இல்லை என்றும் சொல்லுங்கள்.",
        "wa_open": "உங்கள் புகார் சுருக்கத்துடன் வாட்ஸ்அப் திறக்கிறது.",
        "code_is": "உங்கள் குடும்பக் குறியீடு {code}. இந்தக் குறியீட்டால் குடும்பத்தினர் இணையலாம்.",
        "share_open": "உங்கள் குடும்ப இணைப்பு பகிரப்படுகிறது.",
        "draft_ent": "மாதாந்திர பங்கை {items} ஆக மாற்றவா? உறுதிப்படுத்த ஆம் என்றும், ரத்து செய்ய இல்லை என்றும் சொல்லுங்கள்.",
        "ent_done": "முடிந்தது. மாதாந்திர பங்கு இப்போது {items}.",
        "ent_bad": "எந்த தானியம், எத்தனை கிலோ? எடுத்துக்காட்டு: அரிசி ஒதுக்கீடு 30 கிலோ.",
        "draft_reset": "இந்த அமர்வில் குடும்பம் செய்த அனைத்துப் பதிவுகளையும் அழிக்கவா? கடையின் மாதிரிப் பதிவுகள் இருக்கும். உறுதிப்படுத்த ஆம் என்று சொல்லுங்கள்.",
        "reset_done": "முடிந்தது. உங்கள் பதிவுகள் அழிக்கப்பட்டன.",
        "ui_done": "முடிந்தது.",
        "download": "உங்கள் கணக்கு விரிதாளாகப் பதிவிறக்கப்படுகிறது.",
        "cancelled": "சரி, ரத்து செய்யப்பட்டது. எதுவும் மாறவில்லை.",
        "caps": "நான் எல்லாவற்றையும் குரலால் செய்ய முடியும். சொல்லுங்கள்: நான் 15 கிலோ அரிசி வாங்கினேன். எவ்வளவு மீதம் என்று கேளுங்கள். அல்லது: உறுப்பினர் சேர், உதவி எண்ணுக்கு அழை, கடைசியை நீக்கு, ஆங்கிலத்தில் பேசு, குடும்பத்தைக் காட்டு, கணக்கைப் பதிவிறக்கு. நீங்கள் என்னிடம் எதையும் கேட்கலாம்.",
        "w_help": "சொல்லுங்கள்: டெமோவை முயற்சி செய், குடும்பத்தை உருவாக்கு, அல்லது குறியீட்டுடன் சேர்.",
        "w_demo": "டெமோ குடும்பத்தைத் திறக்கிறேன்.",
        "w_ask_name": "உங்கள் குடும்பத்திற்கு என்ன பெயர் வைக்கலாம்?",
        "w_ask_worker": "வேலை செய்பவர் யார், எங்கே வேலை செய்கிறார்? எடுத்துக்காட்டு: ரமேஷ் சூரத்தில்.",
        "w_ask_home": "வீட்டில் யார் இருக்கிறார், எங்கே? எடுத்துக்காட்டு: சீதா பல்லியாவில். யாரும் இல்லையென்றால், தவிர் என்று சொல்லுங்கள்.",
        "w_ask_card": "உங்கள் ரேஷன் அட்டை முன்னுரிமை, ஒருவருக்கு 5 கிலோ, அல்லது அந்தியோதயா, குடும்பத்திற்கு 35 கிலோவா?",
        "w_ask_persons": "குடும்பத்தில் எத்தனை பேர் உள்ளனர்?",
        "w_draft": "{name} குடும்பத்தை {count} உறுப்பினர்களுடன் உருவாக்கவா? உருவாக்க ஆம் என்றும், ரத்து செய்ய இல்லை என்றும் சொல்லுங்கள்.",
        "w_created": "உங்கள் குடும்பம் {name} தயார். குறியீடு {code}. குடும்பத்தினர் இணைய அதைப் பகிருங்கள்.",
        "w_retry": "மன்னிக்கவும், புரியவில்லை. தயவுசெய்து மீண்டும் சொல்லுங்கள்.",
        "w_join_ask": "தயவுசெய்து குடும்பக் குறியீட்டைச் சொல்லுங்கள் அல்லது எழுதுங்கள்.",
    },
    "te": {
        "ask_name": "కొత్త సభ్యుడి పేరు ఏమిటి?",
        "ask_place": "{name} ఎక్కడ ఉంటారు లేదా పని చేస్తారు?",
        "draft_add": "{name}, {place}, ని కుటుంబంలో చేర్చాలా? నిర్ధారించడానికి అవును అని, రద్దు చేయడానికి కాదు అని చెప్పండి.",
        "added": "{name} కుటుంబంలో చేర్చబడ్డారు. ఇప్పుడు మీరు వారిని మాట్లాడేవారిగా ఎంచుకోవచ్చు.",
        "full": "కుటుంబంలో ఇప్పటికే గరిష్టంగా {n} మంది సభ్యులు ఉన్నారు.",
        "switched": "సరే, ఇప్పుడు {name} మాట్లాడుతున్నారు.",
        "no_member": "{name} అనే సభ్యుడు కనబడలేదు. సభ్యుడిని చేర్చడానికి, సభ్యుడిని చేర్చు అని చెప్పండి.",
        "lang_set": "సరే, ఇకపై {language} లో మాట్లాడుకుందాం.",
        "draft_call": "ఉచిత హెల్ప్‌లైన్ {number} కి ఇప్పుడు కాల్ చేయాలా? కాల్ చేయడానికి అవును అని, రద్దు చేయడానికి కాదు అని చెప్పండి.",
        "calling": "{number} కి కాల్ మొదలవుతోంది. మీ రసీదు దగ్గర ఉంచుకోండి.",
        "draft_wa": "మీ ఫిర్యాదు సారాంశాన్ని వాట్సాప్‌లో హెల్ప్‌లైన్‌కు పంపాలా? తెరవడానికి అవును అని, రద్దు చేయడానికి కాదు అని చెప్పండి.",
        "wa_open": "మీ ఫిర్యాదు సారాంశంతో వాట్సాప్ తెరుచుకుంటోంది.",
        "code_is": "మీ కుటుంబ కోడ్ {code}. ఈ కోడ్‌తో కుటుంబ సభ్యులు చేరవచ్చు.",
        "share_open": "మీ కుటుంబ లింక్ షేర్ అవుతోంది.",
        "draft_ent": "నెలవారీ వాటాను {items} గా మార్చాలా? నిర్ధారించడానికి అవును అని, రద్దు చేయడానికి కాదు అని చెప్పండి.",
        "ent_done": "అయింది. నెలవారీ వాటా ఇప్పుడు {items}.",
        "ent_bad": "ఏ ధాన్యం, ఎన్ని కిలోలు? ఉదాహరణ: బియ్యం కోటా 30 కిలోలు.",
        "draft_reset": "ఈ సెషన్‌లో కుటుంబం చేసిన అన్ని నమోదులను తొలగించాలా? దుకాణం నమూనా రికార్డులు ఉంటాయి. నిర్ధారించడానికి అవును అని చెప్పండి.",
        "reset_done": "అయింది. మీ నమోదులు తొలగించబడ్డాయి.",
        "ui_done": "అయింది.",
        "download": "మీ ఖాతా స్ప్రెడ్‌షీట్‌గా డౌన్‌లోడ్ అవుతోంది.",
        "cancelled": "సరే, రద్దు చేశాను. ఏమీ మారలేదు.",
        "caps": "నేను అన్నీ గొంతుతో చేయగలను. చెప్పండి: నేను 15 కిలోల బియ్యం తీసుకున్నాను. ఎంత మిగిలిందో అడగండి. లేదా: సభ్యుడిని చేర్చు, హెల్ప్‌లైన్‌కు కాల్ చేయి, చివరిది తొలగించు, ఇంగ్లీష్‌లో మాట్లాడు, కుటుంబాన్ని చూపించు, ఖాతాను డౌన్‌లోడ్ చేయి. మీరు నన్ను ఏదైనా అడగవచ్చు.",
        "w_help": "చెప్పండి: డెమో చూపించు, కుటుంబాన్ని సృష్టించు, లేదా కోడ్‌తో చేరు.",
        "w_demo": "డెమో కుటుంబాన్ని తెరుస్తున్నాను.",
        "w_ask_name": "మీ కుటుంబానికి ఏ పేరు పెడదాం?",
        "w_ask_worker": "పని చేసే సభ్యుడు ఎవరు, ఎక్కడ పని చేస్తారు? ఉదాహరణ: రమేష్ సూరత్‌లో.",
        "w_ask_home": "ఇంట్లో ఎవరు ఉంటారు, ఎక్కడ? ఉదాహరణ: సీత బల్లియాలో. ఎవరూ లేకపోతే, వదిలేయి అని చెప్పండి.",
        "w_ask_card": "మీ రేషన్ కార్డు ప్రాధాన్యత, ఒక్కొక్కరికి 5 కిలోలా, లేదా అంత్యోదయ, కుటుంబానికి 35 కిలోలా?",
        "w_ask_persons": "కుటుంబంలో ఎంత మంది ఉన్నారు?",
        "w_draft": "{name} కుటుంబాన్ని {count} మంది సభ్యులతో సృష్టించాలా? సృష్టించడానికి అవును అని, రద్దు చేయడానికి కాదు అని చెప్పండి.",
        "w_created": "మీ కుటుంబం {name} సిద్ధంగా ఉంది. కోడ్ {code}. కుటుంబం చేరడానికి దీన్ని షేర్ చేయండి.",
        "w_retry": "క్షమించండి, అర్థం కాలేదు. దయచేసి మళ్ళీ చెప్పండి.",
        "w_join_ask": "దయచేసి కుటుంబ కోడ్ చెప్పండి లేదా టైప్ చేయండి.",
    },
}
CM["bho"] = CM["hi"]


def cmsg(lang: str, key: str, **values: object) -> str:
    table = CM.get(lang) or CM["en"]
    return table.get(key, CM["en"][key]).format(**values)


def spoken_code(code: str) -> str:
    """HISSA-2048 -> "HISSA 2 0 4 8", so each character is read out separately."""
    head, _, tail = code.partition("-")
    return f"{head} {' '.join(tail)}" if tail else code
