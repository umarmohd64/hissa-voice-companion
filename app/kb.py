"""Curated, conservative help notes. The rule path serves these verbatim; the LLM may only answer from them."""

from __future__ import annotations

from .rules import has_any, normalise

HELPLINE = {"toll_free": "1967", "ivrs": "14457", "whatsapp": "9868200445", "site": "dfpd.gov.in"}

KB: dict[str, dict] = {
    "onorc": {
        "keys": ["onorc", "one nation", "portab*", "any shop", "other state", "another state", "वन नेशन", "एक देश", "दूसरे राज्य", "दूसरे शहर", "दुसऱ्या राज्य", "दुसऱ्या शहर"],
        "en": "One Nation One Ration Card lets a ration card holder collect the entitled foodgrain from any fair price shop in India. The entitlement stays the same wherever you collect, and the shop verifies you on an ePoS machine.",
        "hi": "वन नेशन वन राशन कार्ड से राशन कार्ड धारक देश की किसी भी उचित मूल्य की दुकान से अपना हक़ का अनाज ले सकता है। आप जहाँ भी लें, हक़ वही रहता है, और दुकान पर ईपोस मशीन से आपकी पहचान होती है।",
        "mr": "वन नेशन वन रेशन कार्डमुळे रेशन कार्डधारक देशातील कोणत्याही रास्त भाव दुकानातून आपल्या हक्काचे धान्य घेऊ शकतो. तुम्ही कुठेही घेतले तरी हक्क तोच राहतो, आणि दुकानात ईपोस मशीनवर तुमची ओळख पटवली जाते.",
    },
    "how_to_collect": {
        "keys": ["how to collect", "how do i collect", "how to get ration", "what to carry", "aadhaar", "aadhar", "आधार", "कैसे लें", "कैसे मिलेगा", "कैसे मिलता", "कसे मिळेल"],
        "en": "Go with the family member whose Aadhaar is linked to the ration card. Verify on the ePoS machine at any fair price shop, collect your grain, and always ask for the receipt.",
        "hi": "राशन कार्ड से जुड़े आधार वाले परिवार के सदस्य के साथ जाएँ। किसी भी उचित मूल्य की दुकान पर ईपोस मशीन से पहचान कराएँ, अनाज लें और रसीद ज़रूर माँगें।",
        "mr": "रेशन कार्डशी आधार जोडलेल्या कुटुंबातील सदस्यासोबत जा. कोणत्याही रास्त भाव दुकानात ईपोस मशीनवर ओळख पटवा, धान्य घ्या आणि पावती नक्की मागा.",
    },
    "entitlement_rules": {
        "keys": ["nfsa", "food security act", "35 kg", "aay", "antyodaya", "priority household", "pmgkay", "garib kalyan", "अंत्योदय", "खाद्य सुरक्षा", "मुफ्त राशन", "मोफत रेशन", "मुफ़्त राशन"],
        "en": "Under the National Food Security Act, priority households get 5 kg of foodgrain per person per month, and Antyodaya households get 35 kg per household per month. Under PMGKAY this grain is free for five years from January 2024.",
        "hi": "राष्ट्रीय खाद्य सुरक्षा अधिनियम में प्राथमिकता वाले परिवारों को प्रति व्यक्ति हर महीने 5 किलो अनाज और अंत्योदय परिवारों को हर महीने 35 किलो अनाज मिलता है। पीएमजीकेएवाई में यह अनाज जनवरी 2024 से पाँच साल तक मुफ़्त है।",
        "mr": "राष्ट्रीय अन्न सुरक्षा कायद्यानुसार प्राधान्य कुटुंबांना प्रति व्यक्ती दरमहा 5 किलो धान्य आणि अंत्योदय कुटुंबांना दरमहा 35 किलो धान्य मिळते. पीएमजीकेएवाय अंतर्गत हे धान्य जानेवारी 2024 पासून पाच वर्षे मोफत आहे.",
    },
    "helpline": {
        "keys": ["helpline", "1967", "14457", "toll free", "complaint number", "phone number", "हेल्पलाइन", "हेल्पलाईन", "टोल फ्री", "शिकायत नंबर"],
        "en": "The free national PDS helpline is 1967. There is also the Anna Sahayata IVRS on 14457. Details are on dfpd.gov.in.",
        "hi": "राष्ट्रीय पीडीएस की मुफ़्त हेल्पलाइन 1967 है। अन्न सहायता आईवीआरएस 14457 भी है। जानकारी dfpd.gov.in पर है।",
        "mr": "राष्ट्रीय पीडीएस ची मोफत हेल्पलाइन 1967 आहे. अन्न सहायता आयव्हीआरएस 14457 देखील आहे. माहिती dfpd.gov.in वर आहे.",
    },
    "refused": {
        "keys": ["what should i do", "what to do if", "if the shop", "दुकानदार मना", "क्या करें अगर", "क्या करूं", "काय करू"],
        "en": "If a shop refuses or gives less: stay calm, ask for the ePoS receipt, note the date, time and shop, then call 1967. HISSA keeps your record and can prepare a summary for the call.",
        "hi": "अगर दुकान मना करे या कम दे: शांत रहें, ईपोस रसीद माँगें, तारीख़, समय और दुकान लिख लें, फिर 1967 पर फ़ोन करें। हिस्सा आपका रिकॉर्ड रखता है और फ़ोन के लिए सारांश बना सकता है।",
        "mr": "दुकानाने नकार दिला किंवा कमी दिले तर: शांत राहा, ईपोस पावती मागा, तारीख, वेळ आणि दुकान लिहून ठेवा, मग 1967 वर फोन करा. हिस्सा तुमची नोंद ठेवतो आणि फोनसाठी सारांश तयार करू शकतो.",
    },
    "mera_ration": {
        "keys": ["mera ration", "मेरा राशन", "माझे रेशन"],
        "en": "The Mera Ration app from the Government of India helps you check ration card details and find fair price shops near you.",
        "hi": "भारत सरकार का मेरा राशन ऐप आपको राशन कार्ड की जानकारी देखने और पास की उचित मूल्य की दुकानें खोजने में मदद करता है।",
        "mr": "भारत सरकारचे मेरा राशन अॅप तुम्हाला रेशन कार्डची माहिती पाहण्यास आणि जवळची रास्त भाव दुकाने शोधण्यास मदत करते.",
    },
    "privacy": {
        "keys": ["privacy", "data safe", "is my data", "safe to use", "personal data", "गोपनीयता", "डेटा सुरक्षित", "आधार नंबर", "माहिती सुरक्षित"],
        "en": "HISSA does not ask for Aadhaar or ration card numbers. It keeps only the kilos you tell it, the place and the date, and a removed entry stays in an audit trail.",
        "hi": "हिस्सा आपसे आधार या राशन कार्ड नंबर नहीं माँगता। वह सिर्फ़ आपके बताए किलो, जगह और तारीख़ रखता है, और हटाई गई प्रविष्टि जाँच के लिए रिकॉर्ड में रहती है।",
        "mr": "हिस्सा तुमच्याकडे आधार किंवा रेशन कार्ड क्रमांक मागत नाही. तो फक्त तुम्ही सांगितलेले किलो, ठिकाण आणि तारीख ठेवतो, आणि काढलेली नोंद तपासणीसाठी नोंदीत राहते.",
    },
    "what_is_hissa": {
        "keys": ["what is hissa", "who are you", "what is this", "about hissa", "हिस्सा क्या", "आप कौन", "तुम कौन", "तुम्ही कोण", "हिस्सा म्हणजे"],
        "en": "HISSA is a voice-first helper for migrant families. It keeps one shared record of ration collected in different places and flags differences with official records for verification.",
        "hi": "हिस्सा प्रवासी परिवारों के लिए आवाज़ से चलने वाला सहायक है। यह अलग-अलग जगह लिए गए राशन का एक साझा रिकॉर्ड रखता है और सरकारी रिकॉर्ड से अंतर को जाँच के लिए दिखाता है।",
        "mr": "हिस्सा हा स्थलांतरित कुटुंबांसाठी आवाजावर चालणारा सहाय्यक आहे. तो वेगवेगळ्या ठिकाणी घेतलेल्या रेशनची एक सामायिक नोंद ठेवतो आणि अधिकृत नोंदींशी फरक पडताळणीसाठी दाखवतो.",
    },
}


def match(text: str) -> str | None:
    text = normalise(text)
    best, best_hits = None, 0
    for topic, entry in KB.items():
        hits = sum(1 for key in entry["keys"] if has_any(text, [key]))
        if hits > best_hits:
            best, best_hits = topic, hits
    return best


def answer(topic: str, lang: str) -> tuple[str, str]:
    """Return (text, language of the text). Languages without a translated note fall back to English."""
    entry = KB.get(topic)
    if not entry:
        return "", "en"
    code = "hi" if lang == "bho" else lang
    if code in entry:
        return entry[code], code
    return entry["en"], "en"


def grounding_text() -> str:
    return "\n".join(f"- {t}: {e['en']}" for t, e in KB.items())
