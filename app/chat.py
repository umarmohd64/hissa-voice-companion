"""Offline small talk and arithmetic, so HISSA never goes silent on a casual or maths question.

These answers need no AI and no network. Each ends with a polite pointer back to what HISSA is for. The
arithmetic goes through a tiny safe evaluator (numbers and + - * / only), never eval().
"""

from __future__ import annotations

import ast
import operator
import re
from typing import Optional

from . import rules
from .langs import msg

C: dict[str, dict[str, str]] = {
    "en": {
        "how": "I am doing well, thank you for asking.",
        "who": "I am HISSA, a voice assistant that helps your family keep track of your ration.",
        "bye": "Goodbye! Come back anytime to check your ration.",
        "calc": "That comes to {result}.",
        "nudge": "Please ask me about your ration: what you collected, what is left, or what to do if the shop refuses.",
    },
    "hi": {
        "how": "मैं ठीक हूँ, पूछने के लिए शुक्रिया।",
        "who": "मैं हिस्सा हूँ, एक वॉइस असिस्टेंट जो आपके परिवार के राशन का हिसाब रखने में मदद करता है।",
        "bye": "अलविदा! राशन देखने के लिए कभी भी लौट आइए।",
        "calc": "जवाब {result} है।",
        "nudge": "कृपया मुझसे अपने राशन के बारे में पूछिए: आपने क्या लिया, कितना बाकी है, या दुकान मना करे तो क्या करें।",
    },
    "bho": {
        "how": "हम ठीक बानी, पूछे खातिर धन्यवाद।",
        "who": "हम हिस्सा बानी, परिवार के राशन के हिसाब रखे में मदद करे वाला वॉइस असिस्टेंट।",
        "bye": "फेर मिलब! राशन देखे खातिर कबो आईं।",
        "calc": "जवाब {result} बा।",
        "nudge": "कृपया हमसे आपन राशन के बारे में पूछीं: रउआ का लिहनी, कतना बाकी बा, भा दुकान मना करे त का करीं।",
    },
    "mr": {
        "how": "मी ठीक आहे, विचारल्याबद्दल धन्यवाद.",
        "who": "मी हिस्सा आहे, कुटुंबाच्या रेशनचा हिशेब ठेवायला मदत करणारा व्हॉइस असिस्टंट.",
        "bye": "निरोप! रेशन पाहण्यासाठी केव्हाही परत या.",
        "calc": "उत्तर {result} आहे.",
        "nudge": "कृपया मला तुमच्या रेशनबद्दल विचारा: तुम्ही काय घेतले, किती शिल्लक आहे, किंवा दुकानदाराने नकार दिल्यास काय करावे.",
    },
    "gu": {
        "how": "હું મજામાં છું, પૂછવા બદલ આભાર.",
        "who": "હું હિસ્સા છું, તમારા પરિવારના રાશનનો હિસાબ રાખવામાં મદદ કરતો વૉઇસ આસિસ્ટન્ટ.",
        "bye": "આવજો! રાશન જોવા માટે ગમે ત્યારે પાછા આવજો.",
        "calc": "જવાબ {result} છે.",
        "nudge": "કૃપા કરીને મને તમારા રાશન વિશે પૂછો: તમે શું લીધું, કેટલું બાકી છે, અથવા દુકાન ના પાડે તો શું કરવું.",
    },
    "bn": {
        "how": "আমি ভালো আছি, জিজ্ঞাসা করার জন্য ধন্যবাদ।",
        "who": "আমি হিস্সা, আপনার পরিবারের রেশনের হিসাব রাখতে সাহায্য করা একটি ভয়েস সহকারী।",
        "bye": "বিদায়! রেশন দেখতে যেকোনো সময় ফিরে আসুন।",
        "calc": "উত্তর {result}।",
        "nudge": "অনুগ্রহ করে আমাকে আপনার রেশন সম্পর্কে জিজ্ঞাসা করুন: কী নিয়েছেন, কত বাকি, বা দোকান না দিলে কী করবেন।",
    },
    "ta": {
        "how": "நான் நலமாக இருக்கிறேன், கேட்டதற்கு நன்றி.",
        "who": "நான் ஹிஸ்ஸா, உங்கள் குடும்பத்தின் ரேஷன் கணக்கை வைத்துக்கொள்ள உதவும் குரல் உதவியாளர்.",
        "bye": "போய் வாருங்கள்! ரேஷன் பார்க்க எப்போது வேண்டுமானாலும் வாருங்கள்.",
        "calc": "விடை {result}.",
        "nudge": "தயவுசெய்து உங்கள் ரேஷன் பற்றி என்னிடம் கேளுங்கள்: என்ன வாங்கினீர்கள், எவ்வளவு மீதம், கடை மறுத்தால் என்ன செய்வது.",
    },
    "te": {
        "how": "నేను బాగున్నాను, అడిగినందుకు ధన్యవాదాలు.",
        "who": "నేను హిస్సా, మీ కుటుంబ రేషన్ లెక్కలు ఉంచడంలో సహాయపడే వాయిస్ అసిస్టెంట్.",
        "bye": "వెళ్ళొస్తాను! రేషన్ చూడటానికి ఎప్పుడైనా రండి.",
        "calc": "సమాధానం {result}.",
        "nudge": "దయచేసి మీ రేషన్ గురించి అడగండి: ఏమి తీసుకున్నారు, ఎంత మిగిలింది, దుకాణం నిరాకరిస్తే ఏమి చేయాలి.",
    },
}


BUSY = {
    "en": "I could not think that through right now. Please try again in a few seconds, or ask me about your ration.",
    "hi": "अभी मैं इसका जवाब नहीं सोच पाया। कृपया कुछ सेकंड बाद फिर कोशिश करें, या अपने राशन के बारे में पूछें।",
    "bho": "अभी हम एकर जवाब ना सोच पवनी। कुछ सेकंड बाद फेर कोशिश करीं, भा आपन राशन के बारे में पूछीं।",
    "mr": "मला आत्ता याचे उत्तर सुचले नाही. कृपया काही सेकंदांनी पुन्हा प्रयत्न करा, किंवा तुमच्या रेशनबद्दल विचारा.",
    "gu": "હું અત્યારે તેનો જવાબ વિચારી શક્યો નહીં. કૃપા કરીને થોડીવાર પછી ફરી પ્રયાસ કરો, અથવા તમારા રાશન વિશે પૂછો.",
    "bn": "আমি এখন এর উত্তর ভাবতে পারিনি। কিছুক্ষণ পরে আবার চেষ্টা করুন, অথবা আপনার রেশন সম্পর্কে জিজ্ঞাসা করুন।",
    "ta": "இப்போது என்னால் இதற்குப் பதில் சொல்ல முடியவில்லை. சில விநாடிகளில் மீண்டும் முயற்சி செய்யுங்கள், அல்லது உங்கள் ரேஷன் பற்றிக் கேளுங்கள்.",
    "te": "ఇప్పుడు దీనికి సమాధానం ఆలోచించలేకపోయాను. కొన్ని సెకన్ల తర్వాత మళ్ళీ ప్రయత్నించండి, లేదా మీ రేషన్ గురించి అడగండి.",
}


def cmsg(lang: str, key: str, **values: object) -> str:
    if key == "busy":
        return BUSY.get(lang, BUSY["en"])
    table = C.get(lang) or C["en"]
    return table.get(key, C["en"][key]).format(**values)


def nudge(lang: str) -> str:
    return cmsg(lang, "nudge")


HOW = [
    "how are you", "how r u", "how do you do", "how's it going", "hows it going", "how are things", "what's up", "whats up", "sup",
    "कैसे हो", "कैसी हो", "कैसे हैं", "कैसी हैं", "आप कैसे", "आप कैसी", "तुम कैसे", "तुम कैसी", "कइसन बानी", "कइसे बानी", "का हाल",
    "कसे आहात", "कसा आहेस", "कशी आहेस", "कसे आहेस", "कसं काय", "कसं आहेस",
    "કેમ છો", "કેમ છે", "કેવા છો", "কেমন আছেন", "কেমন আছো", "কেমন আছ", "কি খবর",
    "எப்படி இருக்கிறீர்கள்", "எப்படி இருக்கிற", "எப்படி இருக்க", "எப்படி இருக்கீங்க", "ఎలా ఉన్నారు", "ఎలా ఉన్నావు", "ఎలా ఉన్నారు",
]
WHO = [
    "who are you", "what are you", "your name", "what is your name", "what's your name", "introduce yourself", "who made you",
    "तुम कौन", "आप कौन", "तुम्हारा नाम", "आपका नाम", "तेरा नाम", "तू कौन", "तू कोण", "तुम्ही कोण", "तुमचे नाव", "तुझे नाव",
    "तू के हउव", "रउआ के हईं", "तोहार नाम", "आपन नाम", "તમે કોણ", "તું કોણ", "તમારું નામ", "તારું નામ",
    "তুমি কে", "আপনি কে", "আপনার নাম", "তোমার নাম", "நீங்கள் யார்", "நீ யார்", "உன் பெயர்", "உங்கள் பெயர்", "మీరు ఎవరు", "నువ్వు ఎవరు", "మీ పేరు", "నీ పేరు",
]
BYE = [
    "bye", "goodbye", "good bye", "see you", "good night", "take care", "अलविदा", "बाय", "फिर मिलेंगे", "शुभ रात्रि", "निरोप", "टाटा",
    "આવજો", "આવજો", "বিদায়", "টাটা", "பிறகு பார்க்கலாம்", "போய் வருகிறேன்", "టాటా", "వెళ్ళొస్తాను",
]

OPS = {
    "+": ["plus", "added to", "add", "जोड़", "जोड़ो", "जोड़कर", "प्लस", "बेरीज", "अधिक", "ઉમેરો", "પ્લસ", "যোগ", "প্লাস", "கூட்டு", "ப்ளஸ்", "కలుపు", "ప్లస్"],
    "-": ["minus", "subtract", "घटा", "घटाओ", "माइनस", "वजा", "ઓછા", "માઈનસ", "বিয়োগ", "মাইনাস", "கழி", "மைனஸ்", "తీసివేయి", "మైనస్"],
    "*": ["multiplied by", "times", "into", "गुणा", "गुना", "गुणाकार", "ગુણા", "গুণ", "பெருக்கல்", "பெருக்கு", "గుణించు", "రెట్లు"],
    "/": ["divided by", "over", "भाग", "बटा", "भागाकार", "ભાગ", "ভাগ", "வகு", "భాగించు"],
}
PERCENT = r"(?:%|percent|per cent|प्रतिशत|फीसदी|टक्के|टक्का|ટકા|শতাংশ|சதவீதம்|శాతం)"
OF = r"(?:of|का|की|के|चे|ची|चा|ના|ની|এর|இன்|యొక్క)"

_NUM = r"\d+(?:\.\d+)?"
_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def _words_to_digits(text: str) -> str:
    ones = "|".join(sorted(rules.ENGLISH_ONES, key=len, reverse=True))
    tens = "|".join(sorted(rules.ENGLISH_TENS, key=len, reverse=True))
    small = "|".join(w for w in rules.ENGLISH_ONES if rules.ENGLISH_ONES[w] < 10)
    english = re.compile(rf"(?<![a-z])((?:{tens})(?:[\s-]+(?:{small}))?|{ones})(?![a-z])")
    text = english.sub(lambda m: f" {rules._word_value(m.group(1)):g} ", text)
    native = {w: v for w, v in rules.INDIC_NUMBERS.items() if not w.isascii()}
    pattern = re.compile("|".join(sorted(map(re.escape, native), key=len, reverse=True)))
    return pattern.sub(lambda m: f" {native[m.group(0)]:g} ", text)


def _op_words(text: str) -> str:
    for symbol, words in OPS.items():
        for word in sorted(words, key=len, reverse=True):
            esc = re.escape(word)
            text = re.sub(rf"(?<![a-z]){esc}(?![a-z])" if word.isascii() else esc, f" {symbol} ", text)
    return text


def _evaluate(node) -> float:
    if isinstance(node, ast.Expression):
        return _evaluate(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        return _BIN[type(node.op)](_evaluate(node.left), _evaluate(node.right))
    raise ValueError("unsupported")


def calculate(raw: str) -> Optional[str]:
    """Return the answer to a spoken arithmetic question, or None when it is not one."""
    text = rules.normalise(raw)
    if not text or rules.commodity_spans(text):
        return None  # "5 kg rice plus 3 kg wheat" is a ration entry, not a sum
    text = _words_to_digits(text)
    pct = re.search(rf"({_NUM})\s*{PERCENT}\s*(?:{OF}\s*)?({_NUM})", text)
    if pct:
        expr = f"({pct.group(1)}/100)*{pct.group(2)}"
    else:
        # Hindi/Marathi verb-final forms: "5 में 3 जोड़ो" (add 3 to 5), "10 से 4 घटाओ" (take 4 from 10)
        text = re.sub(rf"({_NUM})\s*(?:में|मध्ये)\s*({_NUM})\s*(?:जोड़ो|जोड़ें|जोड़|मिलाओ|मिलाएं|मिळवा|जोडा)", r"\1 + \2", text)
        text = re.sub(rf"({_NUM})\s*(?:में से|से|मधून)\s*({_NUM})\s*(?:घटाओ|घटा दो|घटाइए|घटाएं|घटा|वजा करा|वजा)", r"\1 - \2", text)
        text = re.sub(rf"({_NUM})\s*(?:को|में)?\s*({_NUM})\s*से\s*(?:गुणा|गुना)", r"\1 * \2", text)
        text = re.sub(rf"({_NUM})\s*(?:को|में)?\s*({_NUM})\s*से\s*भाग", r"\1 / \2", text)
        text = _op_words(text)
        text = re.sub(rf"(?<=\d)\s*[x×]\s*(?=\d)", " * ", text)
        text = text.replace("÷", "/").replace("−", "-")
        match = re.search(rf"{_NUM}(?:\s*(?:[+*/]|\s-\s)\s*{_NUM})+", text)
        if not match:
            return None
        expr = re.sub(r"\s+", "", match.group(0))
    try:
        value = _evaluate(ast.parse(expr, mode="eval"))
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    if abs(value) > 1e12:
        return None
    return f"{round(value, 4):g}"


def offline_reply(raw: str, lang: str) -> Optional[tuple[str, str]]:
    """(kind, reply) for small talk or a sum, with a polite pointer back to rations; None if neither."""
    text = rules.normalise(raw)
    if not text:
        return None
    if rules.has_any(text, WHO):
        return "chat", cmsg(lang, "who") + " " + msg(lang, "greet")
    if rules.has_any(text, HOW):
        return "chat", cmsg(lang, "how") + " " + msg(lang, "greet")
    if rules.has_any(text, BYE) and len(rules.tokens(text)) <= 4:
        return "chat", cmsg(lang, "bye")
    result = calculate(raw)
    if result is not None:
        return "chat", cmsg(lang, "calc", result=result) + " " + nudge(lang)
    return None
