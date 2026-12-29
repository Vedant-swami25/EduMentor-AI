"""Language-aware TTS text normalization for Hindi, Hinglish, and English.

This module prepares text strictly for speech synthesis — it NEVER mutates
display transcripts, lesson notes, or WebVTT captions.

Why this exists:
- Mithi v1 Edge routes every Latin-script word (``LATIN_RUN``) through English
  G2P (``misaki.en``). When Hinglish is written in Roman script (e.g.,
  ``"Ab hum samajhte hain..."``), Hindi words are pronounced with an American
  English accent.
- Converting Hindi classroom words to Devanagari while preserving English
  academic/technical terms in Latin script lets Mithi speak Hindi with native
  Hindi phonemes and English terms cleanly in English.
- Expanding scientific units, math symbols, chemical formulas, and common
  abbreviations fixes issues like ``kg`` -> "kay-jee" and ``m/s²`` -> "M S ka varg".
"""
from __future__ import annotations

import re

# Bump whenever normalization rules change so stale cached WAVs are never reused.
TTS_NORMALIZATION_VERSION = "v2"

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_WORD_RE = re.compile(r"[A-Za-z][A-Za-z']*")
_TOKEN_RE = re.compile(r"([A-Za-z][A-Za-z']*|[\u0900-\u097F]+|\d+(?:\.\d+)?|[^\sA-Za-z\u0900-\u097F\d]+|\s+)")

# ---------------------------------------------------------------------------
# High-precision Roman-Hindi -> Devanagari lexicon (unambiguous words only).
# English academic/technical words are intentionally excluded so they remain
# in Latin script and are spoken cleanly as English terms.
# ---------------------------------------------------------------------------
_ROMAN_HI_LEXICON: dict[str, str] = {
    # Greetings & classroom cues
    "namaste": "नमस्ते",
    "namaskar": "नमस्कार",
    "pranam": "प्रणाम",
    "dhanyavaad": "धन्यवाद",
    "dhanyawad": "धन्यवाद",
    "shukriya": "शुक्रिया",
    "swagat": "स्वागत",
    "bachchon": "बच्चों",
    "bachcho": "बच्चो",
    "baccho": "बच्चो",
    "bachche": "बच्चे",
    "bacche": "बच्चे",
    "bachcha": "बच्चा",
    "dosto": "दोस्तो",
    "doston": "दोस्तों",
    "chhatro": "छात्रों",
    "vidyarthi": "विद्यार्थी",
    "adhyapak": "अध्यापक",
    "shikshak": "शिक्षक",
    # Pronouns & demonstratives
    "main": "मैं",
    "hum": "हम",
    "ham": "हम",
    "humein": "हमें",
    "hume": "हमें",
    "humara": "हमारा",
    "humare": "हमारे",
    "humari": "हमारी",
    "hamara": "हमारा",
    "hamare": "हमारे",
    "hamari": "हमारी",
    "mera": "मेरा",
    "mere": "मेरे",
    "meri": "मेरी",
    "mujhe": "मुझे",
    "mujhse": "मुझसे",
    "aap": "आप",
    "aapka": "आपका",
    "aapke": "आपके",
    "aapki": "आपकी",
    "aapko": "आपको",
    "aapse": "आपसे",
    "tum": "तुम",
    "tumhara": "तुम्हारा",
    "tumhare": "तुम्हारे",
    "tumhari": "तुम्हारी",
    "tumhe": "तुम्हें",
    "yeh": "यह",
    "ye": "ये",
    "woh": "वह",
    "wo": "वो",
    "ve": "वे",
    "unhe": "उन्हें",
    "unhein": "उन्हें",
    "unka": "उनका",
    "unke": "उनके",
    "unki": "उनकी",
    "unse": "उनसे",
    "inka": "इनका",
    "inke": "इनके",
    "inki": "इनकी",
    "inhe": "इन्हें",
    "inhein": "इन्हें",
    "inse": "इनसे",
    "iska": "इसका",
    "iske": "इसके",
    "iski": "इसकी",
    "isko": "इसको",
    "isme": "इसमें",
    "ismein": "इसमें",
    "isse": "इससे",
    "uska": "उसका",
    "uske": "उसके",
    "uski": "उसकी",
    "usko": "उसको",
    "usme": "उसमें",
    "usmein": "उसमें",
    "usse": "उससे",
    "apna": "अपना",
    "apne": "अपने",
    "apni": "अपनी",
    "apno": "अपनों",
    "khud": "खुद",
    "swayam": "स्वयं",
    "jiska": "जिसका",
    "jiske": "जिसके",
    "jiski": "जिसकी",
    "jisko": "जिसको",
    "jisme": "जिसमें",
    "jismein": "जिसमें",
    "jisse": "जिससे",
    "jinhe": "जिन्हें",
    "jinka": "जिनका",
    "jinke": "जिनके",
    "jinki": "जिनकी",
    "jise": "जिसे",
    "kiska": "किसका",
    "kiske": "किसके",
    "kiski": "किसकी",
    "kisko": "किसको",
    "kisi": "किसी",
    "koi": "कोई",
    "sab": "सब",
    "sabhi": "सभी",
    "sabko": "सबको",
    "kuch": "कुछ",
    "kuchh": "कुछ",
    "kaun": "कौन",
    "kya": "क्या",
    "kyon": "क्यों",
    "kyun": "क्यों",
    "kyu": "क्यों",
    "kab": "कब",
    "kabhi": "कभी",
    "kahan": "कहाँ",
    "kahaan": "कहाँ",
    "kaha": "कहा",
    "kaise": "कैसे",
    "kaisa": "कैसा",
    "kaisi": "कैसी",
    "kitna": "कितना",
    "kitne": "कितने",
    "kitni": "कितनी",
    # Postpositions, connectors, adverbs
    "ka": "का",
    "ke": "के",
    "ki": "की",
    "ko": "को",
    "se": "से",
    "mein": "में",
    "ne": "ने",
    "par": "पर",
    "aur": "और",
    "evam": "एवं",
    "tatha": "तथा",
    "athva": "अथवा",
    "ya": "या",
    "lekin": "लेकिन",
    "magar": "मगर",
    "parantu": "परंतु",
    "kintu": "किंतु",
    "kyunki": "क्योंकि",
    "kyuki": "क्योंकि",
    "kyonki": "क्योंकि",
    "isliye": "इसलिए",
    "isiliye": "इसीलिए",
    "jab": "जब",
    "tab": "तब",
    "tabhi": "तभी",
    "agar": "अगर",
    "yadi": "यदि",
    "phir": "फिर",
    "fir": "फिर",
    "bhi": "भी",
    "sirf": "सिर्फ",
    "kewal": "केवल",
    "keval": "केवल",
    "bas": "बस",
    "tak": "तक",
    "bina": "बिना",
    "bagair": "बगैर",
    "wala": "वाला",
    "wale": "वाले",
    "wali": "वाली",
    "tarah": "तरह",
    "liye": "लिए",
    "liya": "लिया",
    "baare": "बारे",
    "bare": "बारे",
    "dvara": "द्वारा",
    "dwara": "द्वारा",
    "jaise": "जैसे",
    "jaisa": "जैसा",
    "jaisi": "जैसी",
    "waise": "वैसे",
    "waisa": "वैसा",
    "waisi": "वैसी",
    "aise": "ऐसे",
    "aisa": "ऐसा",
    "aisi": "ऐसी",
    "hamesha": "हमेशा",
    "aksar": "अक्सर",
    "ab": "अब",
    "abhi": "अभी",
    "aaj": "आज",
    "kal": "कल",
    "parson": "परसों",
    "arthat": "अर्थात",
    "yaani": "यानी",
    "yani": "यानी",
    "matlab": "मतलब",
    "yahan": "यहाँ",
    "yaha": "यहाँ",
    "yahin": "यहीं",
    "wahan": "वहाँ",
    "waha": "वहाँ",
    "wahin": "वहीं",
    "idhar": "इधर",
    "udhar": "उधर",
    "bahar": "बाहर",
    "andar": "अंदर",
    "upar": "ऊपर",
    "niche": "नीचे",
    "neeche": "नीचे",
    "pehle": "पहले",
    "pahle": "पहले",
    "baad": "बाद",
    "saath": "साथ",
    "sath": "साथ",
    "paas": "पास",
    "door": "दूर",
    "dur": "दूर",
    "aage": "आगे",
    "peeche": "पीछे",
    "piche": "पीछे",
    "beech": "बीच",
    "charo": "चारों",
    "taraf": "तरफ",
    "bilkul": "बिल्कुल",
    "vaastav": "वास्तव",
    "vastav": "वास्तव",
    "asli": "असली",
    "asal": "असल",
    "zaroor": "ज़रूर",
    "jarur": "ज़रूर",
    "shayad": "शायद",
    "nahi": "नहीं",
    "nahin": "नहीं",
    "na": "ना",
    "mat": "मत",
    "lagbhag": "लगभग",
    "jyadatar": "ज़्यादातर",
    "zyadatar": "ज़्यादातर",
    "dheere": "धीरे",
    "dhire": "धीरे",
    "jaldi": "जल्दी",
    "turant": "तुरंत",
    "seedhe": "सीधे",
    "sidhe": "सीधे",
    "saamne": "सामने",
    "samne": "सामने",
    "alawa": "अलावा",
    "bajaye": "बजाय",
    "siva": "सिवा",
    "dauran": "दौरान",
    "khas": "खास",
    "mukhya": "मुख्य",
    # Core verbs & auxiliaries
    "hai": "है",
    "hain": "हैं",
    "tha": "था",
    "the": "थे",
    "thi": "थी",
    "thin": "थीं",
    "hota": "होता",
    "hote": "होते",
    "hoti": "होती",
    "hua": "हुआ",
    "hue": "हुए",
    "hui": "हुई",
    "hoga": "होगा",
    "hogi": "होगी",
    "honge": "होंगे",
    "hona": "होना",
    "hone": "होने",
    "ho": "हो",
    "hon": "हों",
    "hoke": "होकर",
    "hokar": "होकर",
    "kar": "कर",
    "kara": "करा",
    "kare": "करें",
    "karen": "करें",
    "karein": "करें",
    "karenge": "करेंगे",
    "karega": "करेगा",
    "karegi": "करेगी",
    "karna": "करना",
    "karne": "करने",
    "karni": "करनी",
    "karta": "करता",
    "karte": "करते",
    "karti": "करती",
    "karke": "करके",
    "karo": "करो",
    "kariye": "करिए",
    "kijiye": "कीजिए",
    "kiya": "किया",
    "kiye": "किए",
    "diya": "दिया",
    "diye": "दिए",
    "deta": "देता",
    "dete": "देते",
    "deti": "देती",
    "dena": "देना",
    "dene": "देने",
    "denge": "देंगे",
    "dijiye": "दीजिए",
    "leta": "लेता",
    "lete": "लेते",
    "leti": "लेती",
    "lena": "लेना",
    "lene": "लेने",
    "lenge": "लेंगे",
    "lijiye": "लीजिए",
    "gaya": "गया",
    "gaye": "गए",
    "gayi": "गई",
    "aaya": "आया",
    "aaye": "आए",
    "aayi": "आई",
    "aata": "आता",
    "aate": "आते",
    "aati": "आती",
    "aana": "आना",
    "aane": "आने",
    "aaega": "आएगा",
    "aayega": "आएगा",
    "aayegi": "आएगी",
    "jata": "जाता",
    "jate": "जाते",
    "jati": "जाती",
    "jaata": "जाता",
    "jaate": "जाते",
    "jaati": "जाती",
    "jana": "जाना",
    "jane": "जाने",
    "jayega": "जाएगा",
    "jayegi": "जाएगी",
    "jayenge": "जाएँगे",
    "jao": "जाओ",
    "raha": "रहा",
    "rahe": "रहे",
    "rahi": "रही",
    "rahna": "रहना",
    "rehta": "रहता",
    "rehte": "रहते",
    "rehti": "रहती",
    "rahta": "रहता",
    "rahte": "रहते",
    "rahti": "रहती",
    "rahega": "रहेगा",
    "rahegi": "रहेगी",
    "rahenge": "रहेंगे",
    "sakta": "सकता",
    "sakte": "सकते",
    "sakti": "सकती",
    "sake": "सके",
    "sakega": "सकेगा",
    "sakenge": "सकेंगे",
    "chahiye": "चाहिए",
    "chahte": "चाहते",
    "chahti": "चाहती",
    "chahta": "चाहता",
    "chahie": "चाहिए",
    "milta": "मिलता",
    "milte": "मिलते",
    "milti": "मिलती",
    "milna": "मिलना",
    "mila": "मिला",
    "mile": "मिले",
    "mili": "मिली",
    "milega": "मिलेगा",
    "milegi": "मिलेगी",
    "milkar": "मिलकर",
    "bana": "बना",
    "bane": "बने",
    "bani": "बनी",
    "banata": "बनाता",
    "banate": "बनाते",
    "banati": "बनाती",
    "banaya": "बनाया",
    "banaye": "बनाए",
    "banayi": "बनाई",
    "banane": "बनाने",
    "banana": "बनाना",
    "banaiye": "बनाइए",
    "banta": "बनता",
    "bante": "बनते",
    "banti": "बनती",
    "banega": "बनेगा",
    "samajh": "समझ",
    "samajhna": "समझना",
    "samajhne": "समझने",
    "samajhta": "समझता",
    "samajhte": "समझते",
    "samajhti": "समझती",
    "samjhe": "समझें",
    "samjhein": "समझें",
    "samjhenge": "समझेंगे",
    "samjhega": "समझेगा",
    "samjho": "समझो",
    "samjhiye": "समझिए",
    "samjhaya": "समझाया",
    "samjhate": "समझाते",
    "samjha": "समझा",
    "seekh": "सीख",
    "seekhna": "सीखना",
    "seekhne": "सीखने",
    "seekhta": "सीखता",
    "seekhte": "सीखते",
    "seekhti": "सीखती",
    "seekhen": "सीखें",
    "seekhenge": "सीखेंगे",
    "sikhte": "सीखते",
    "sikhenge": "सीखेंगे",
    "sikha": "सीखा",
    "padh": "पढ़",
    "padhna": "पढ़ना",
    "padhne": "पढ़ने",
    "padhte": "पढ़ते",
    "padhta": "पढ़ता",
    "padhti": "पढ़ती",
    "padha": "पढ़ा",
    "padhenge": "पढ़ेंगे",
    "likh": "लिख",
    "likhna": "लिखना",
    "likhne": "लिखने",
    "likhte": "लिखते",
    "likhta": "लिखता",
    "likhti": "लिखती",
    "likha": "लिखा",
    "likhenge": "लिखेंगे",
    "dekh": "देख",
    "dekha": "देखा",
    "dekhe": "देखें",
    "dekhein": "देखें",
    "dekhte": "देखते",
    "dekhta": "देखता",
    "dekhti": "देखती",
    "dekhna": "देखना",
    "dekhne": "देखने",
    "dekhenge": "देखेंगे",
    "dekho": "देखो",
    "dekhiye": "देखिए",
    "bata": "बता",
    "batao": "बताओ",
    "bataiye": "बताइए",
    "batata": "बताता",
    "batate": "बताते",
    "batati": "बताती",
    "bataya": "बताया",
    "bataye": "बताएँ",
    "batayein": "बताएँ",
    "sun": "सुन",
    "suno": "सुनो",
    "suniye": "सुनिए",
    "sunte": "सुनते",
    "soch": "सोच",
    "socho": "सोचो",
    "sochiye": "सोचिए",
    "sochte": "सोचते",
    "socha": "सोचा",
    "rakh": "रख",
    "rakho": "रखो",
    "rakhiye": "रखिए",
    "rakhta": "रखता",
    "rakhte": "रखते",
    "rakhti": "रखती",
    "rakha": "रखा",
    "rakhe": "रखें",
    "rakhna": "रखना",
    "kaam": "काम",
    "lagta": "लगता",
    "lagte": "लगते",
    "lagti": "लगती",
    "laga": "लगा",
    "lage": "लगे",
    "lagane": "लगाने",
    "lagaya": "लगाया",
    "badhta": "बढ़ता",
    "badhte": "बढ़ते",
    "badhti": "बढ़ती",
    "badhna": "बढ़ना",
    "ghatata": "घटाता",
    "ghatati": "घटाती",
    "ghatta": "घटता",
    "badal": "बदल",
    "badalta": "बदलता",
    "badalte": "बदलते",
    "badalti": "बदलती",
    "badla": "बदला",
    "badlav": "बदलाव",
    "nikalta": "निकलता",
    "nikalte": "निकलते",
    "nikalti": "निकलती",
    "nikal": "निकल",
    "chalta": "चलता",
    "chalte": "चलते",
    "chalti": "चलती",
    "chal": "चल",
    "chalo": "चलो",
    "chaliye": "चलिए",
    "rukta": "रुकता",
    "ruk": "रुक",
    "ruko": "रुको",
    "pata": "पता",
    "jod": "जोड़",
    "jodte": "जोड़ते",
    "jodna": "जोड़ना",
    "ghata": "घटा",
    "ghatana": "घटाना",
    "guna": "गुणा",
    "bhaag": "भाग",
    "bhag": "भाग",
    "maap": "माप",
    "naap": "नाप",
    "ginti": "गिनती",
    "pahunch": "पहुँच",
    "pahunchta": "पहुँचता",
    "pahunche": "पहुँचे",
    "dikhata": "दिखाता",
    "dikhate": "दिखाते",
    "dikhati": "दिखाती",
    "dikhta": "दिखता",
    "dikhte": "दिखते",
    "chhod": "छोड़",
    "chhodta": "छोड़ता",
    "chhodte": "छोड़ते",
    "chhodti": "छोड़ती",
    "bolte": "बोलते",
    "bolta": "बोलता",
    "bolna": "बोलना",
    "kehte": "कहते",
    "kehta": "कहता",
    "kehti": "कहती",
    "kahte": "कहते",
    "kahta": "कहता",
    "kehlata": "कहलाता",
    "kehlate": "कहलाते",
    "kehlati": "कहलाती",
    "jaanta": "जानता",
    "jaante": "जानते",
    "jaanti": "जानती",
    "janta": "जानता",
    "jante": "जानते",
    "janti": "जानती",
    "paida": "पैदा",
    "shuru": "शुरू",
    "khatam": "खत्म",
    "khatm": "खत्म",
    "rokta": "रोकता",
    "rokte": "रोकते",
    "maano": "मानो",
    "maaniye": "मानिए",
    "maante": "मानते",
    "dhyaan": "ध्यान",
    "dhyan": "ध्यान",
    "yaad": "याद",
    "kosis": "कोशिश",
    "koshish": "कोशिश",
    # Common adjectives, quantifiers, numbers
    "accha": "अच्छा",
    "achha": "अच्छा",
    "achhi": "अच्छी",
    "acchi": "अच्छी",
    "achhe": "अच्छे",
    "acche": "अच्छे",
    "bura": "बुरा",
    "bada": "बड़ा",
    "bade": "बड़े",
    "badi": "बड़ी",
    "chhota": "छोटा",
    "chota": "छोटा",
    "chhote": "छोटे",
    "chote": "छोटे",
    "chhoti": "छोटी",
    "choti": "छोटी",
    "zyada": "ज़्यादा",
    "jyada": "ज़्यादा",
    "adhik": "अधिक",
    "kam": "कम",
    "thoda": "थोड़ा",
    "thode": "थोड़े",
    "thodi": "थोड़ी",
    "bahut": "बहुत",
    "bohot": "बहुत",
    "saara": "सारा",
    "sara": "सारा",
    "saare": "सारे",
    "sare": "सारे",
    "saari": "सारी",
    "sari": "सारी",
    "sahi": "सही",
    "galat": "गलत",
    "aasaan": "आसान",
    "asan": "आसान",
    "aasani": "आसानी",
    "mushkil": "मुश्किल",
    "kathin": "कठिन",
    "zaroori": "ज़रूरी",
    "jaruri": "ज़रूरी",
    "mahatvapurna": "महत्वपूर्ण",
    "barabar": "बराबर",
    "alag": "अलग",
    "saman": "समान",
    "naya": "नया",
    "naye": "नए",
    "nayi": "नई",
    "purana": "पुराना",
    "purane": "पुराने",
    "purani": "पुरानी",
    "poora": "पूरा",
    "pura": "पूरा",
    "poore": "पूरे",
    "pure": "पूरे",
    "poori": "पूरी",
    "aadha": "आधा",
    "adha": "आधा",
    "pahla": "पहला",
    "pehla": "पहला",
    "pahli": "पहली",
    "pehli": "पहली",
    "dusra": "दूसरा",
    "doosra": "दूसरा",
    "dusri": "दूसरी",
    "doosri": "दूसरी",
    "teesra": "तीसरा",
    "tisra": "तीसरा",
    "chautha": "चौथा",
    "sabse": "सबसे",
    "seedha": "सीधा",
    "sidha": "सीधा",
    "ulta": "उल्टा",
    "tez": "तेज़",
    "tezi": "तेज़ी",
    "garam": "गर्म",
    "garm": "गर्म",
    "thanda": "ठंडा",
    "lamba": "लंबा",
    "chhoda": "चौड़ा",
    "chauda": "चौड़ा",
    "bhaari": "भारी",
    "bhari": "भारी",
    "halka": "हल्का",
    "pakka": "पक्का",
    "saaf": "साफ़",
    "ek": "एक",
    "teen": "तीन",
    "chaar": "चार",
    "paanch": "पाँच",
    "panch": "पाँच",
    "chhe": "छह",
    "saat": "सात",
    "aath": "आठ",
    "nau": "नौ",
    "das": "दस",
    "bees": "बीस",
    "sau": "सौ",
    "hazaar": "हज़ार",
    "hazar": "हज़ार",
    # Common everyday nouns used in school explanations
    "paudha": "पौधा",
    "paudhe": "पौधे",
    "paudhon": "पौधों",
    "patti": "पत्ती",
    "pattiyan": "पत्तियाँ",
    "paani": "पानी",
    "pani": "पानी",
    "hawa": "हवा",
    "suraj": "सूरज",
    "sooraj": "सूरज",
    "dhoop": "धूप",
    "bhojan": "भोजन",
    "khana": "खाना",
    "dharti": "धरती",
    "prithvi": "पृथ्वी",
    "aasmaan": "आसमान",
    "cheez": "चीज़",
    "chiz": "चीज़",
    "cheezein": "चीज़ें",
    "baat": "बात",
    "baatein": "बातें",
    "sawaal": "सवाल",
    "sawal": "सवाल",
    "jawaab": "जवाब",
    "jawab": "जवाब",
    "prashn": "प्रश्न",
    "uttar": "उत्तर",
    "niyam": "नियम",
    "bal": "बल",
    "gati": "गति",
    "urja": "ऊर्जा",
    "shakti": "शक्ति",
    "taap": "ताप",
    "taapman": "तापमान",
    "roshni": "रोशनी",
    "prakash": "प्रकाश",
    "samay": "समय",
    "waqt": "वक्त",
    "jagah": "जगह",
    "disha": "दिशा",
    "tarika": "तरीका",
    "tareeka": "तरीका",
    "tarike": "तरीके",
    "hissa": "हिस्सा",
    "hisse": "हिस्से",
    "sankhya": "संख्या",
    "kul": "कुल",
    "madad": "मदद",
    "upayog": "उपयोग",
    "istemal": "इस्तेमाल",
    "istemaal": "इस्तेमाल",
    "zindagi": "ज़िंदगी",
    "jeevan": "जीवन",
    "jivan": "जीवन",
    "duniya": "दुनिया",
    "udaharan": "उदाहरण",
    "sikka": "सिक्का",
    "sikke": "सिक्के",
    "paasa": "पासा",
    "khel": "खेल",
}

# Context-sensitive short tokens that collide with common English words.
_AMBIGUOUS_HI_MAP = {
    "to": "तो",
    "me": "में",
    "is": "इस",
    "do": "दो",
}

_EN_BEFORE_TO = frozenset({
    "equal", "equals", "used", "going", "need", "needs", "want", "wants", "able", "try", "tries",
    "learn", "how", "due", "next", "close", "back", "move", "moves", "add", "turn", "turns",
    "up", "lead", "leads", "refer", "refers", "similar", "opposite", "directly", "proportional",
    "remember", "welcome", "related", "belongs", "listen", "talk", "easy", "hard", "ready",
    "compare", "compared", "convert", "converted", "connected", "according", "prior",
})
_EN_BEFORE_ME = frozenset({
    "tell", "show", "give", "let", "help", "ask", "call", "follow", "join", "with", "for", "of",
})
_EN_BEFORE_DO = frozenset({
    "how", "why", "what", "when", "where", "we", "you", "they", "i", "to", "can", "will", "not",
    "always", "often", "never", "let",
})
_EN_BEFORE_IS = frozenset({
    "it", "this", "that", "what", "who", "where", "when", "why", "how", "there", "here", "he",
    "she", "which", "force", "mass", "energy", "water", "speed", "light", "heat", "power",
    "area", "volume", "time", "work", "current", "voltage", "value", "answer", "result",
    "formula", "equation", "probability", "photosynthesis", "respiration", "acceleration",
    "electricity", "evaporation", "fraction", "multiplication", "mathematics", "reaction",
})
_HI_VERBS_BEFORE_KI_CONJ = frozenset({
    "hai", "hain", "tha", "the", "thi", "hota", "hote", "hoti", "kaha", "bataya", "batao",
    "batate", "samjhe", "samajhte", "samajhna", "dekha", "dekhte", "dekhein", "socha",
    "sochte", "lagta", "lagte", "maante", "jaante", "jante", "pata", "yaad", "sahi", "matlab",
})

# Chemical formulas -> crisp spoken English tokens (avoids repeating meanings like "water, water")
_CHEM_FORMULAS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bC(?:₆|6)H(?:₁₂|12)O(?:₆|6)\b"), "C six H twelve O six"),
    (re.compile(r"\bH(?:₂|2)SO(?:₄|4)\b"), "H two S O four"),
    (re.compile(r"\bCO(?:₂|2)\b"), "C O two"),
    (re.compile(r"\bH(?:₂|2)O\b"), "H two O"),
    (re.compile(r"\bCH(?:₄|4)\b"), "C H four"),
    (re.compile(r"\bO(?:₂|2)\b"), "O two"),
    (re.compile(r"\bN(?:₂|2)\b"), "N two"),
    (re.compile(r"\bH(?:₂|2)\b"), "H two"),
    (re.compile(r"\bNaCl\b"), "N A C L"),
)

_COMPOUND_UNITS_HI: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bm/s(?:²|\^2)\b"), "मीटर प्रति सेकंड वर्ग"),
    (re.compile(r"\bm/s\b"), "मीटर प्रति सेकंड"),
    (re.compile(r"\bkm/(?:h|hr)\b", re.IGNORECASE), "किलोमीटर प्रति घंटा"),
    (re.compile(r"\bm/min\b", re.IGNORECASE), "मीटर प्रति मिनट"),
    (re.compile(r"\bkg/m(?:³|\^3)\b", re.IGNORECASE), "किलोग्राम प्रति घन मीटर"),
    (re.compile(r"\bg/cm(?:³|\^3)\b", re.IGNORECASE), "ग्राम प्रति घन सेंटीमीटर"),
)

_COMPOUND_UNITS_EN: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bm/s(?:²|\^2)\b"), "meters per second squared"),
    (re.compile(r"\bm/s\b"), "meters per second"),
    (re.compile(r"\bkm/(?:h|hr)\b", re.IGNORECASE), "kilometers per hour"),
    (re.compile(r"\bm/min\b", re.IGNORECASE), "meters per minute"),
    (re.compile(r"\bkg/m(?:³|\^3)\b", re.IGNORECASE), "kilograms per cubic meter"),
    (re.compile(r"\bg/cm(?:³|\^3)\b", re.IGNORECASE), "grams per cubic centimeter"),
)

_UNIT_MAP_HI: tuple[tuple[str, str], ...] = (
    (r"kg\b", "किलोग्राम"),
    (r"km\b", "किलोमीटर"),
    (r"cm(?:²|\^2)", "वर्ग सेंटीमीटर"),
    (r"cm(?:³|\^3)", "घन सेंटीमीटर"),
    (r"m(?:²|\^2)", "वर्ग मीटर"),
    (r"m(?:³|\^3)", "घन मीटर"),
    (r"cm\b", "सेंटीमीटर"),
    (r"mm\b", "मिलीमीटर"),
    (r"mg\b", "मिलीग्राम"),
    (r"mL\b", "मिलीलीटर"),
    (r"ml\b", "मिलीलीटर"),
    (r"kHz\b", "किलोहर्ट्ज़"),
    (r"MHz\b", "मेगाहर्ट्ज़"),
    (r"Hz\b", "हर्ट्ज़"),
    (r"kW\b", "किलोवाट"),
    (r"kPa\b", "किलोपास्कल"),
    (r"Pa\b", "पास्कल"),
    (r"°\s*C\b", "डिग्री सेल्सियस"),
    (r"°\s*F\b", "डिग्री फ़ारेनहाइट"),
    (r"°", "डिग्री"),
    (r"%", "प्रतिशत"),
    (r"Ω", "ओम"),
    (r"g\b", "ग्राम"),
    (r"m\b", "मीटर"),
    (r"N\b", "न्यूटन"),
    (r"J\b", "जूल"),
    (r"W\b", "वाट"),
    (r"V\b", "वोल्ट"),
    (r"A\b", "एम्पीयर"),
)

_UNIT_MAP_EN: tuple[tuple[str, str], ...] = (
    (r"kg\b", "kilograms"),
    (r"km\b", "kilometers"),
    (r"cm(?:²|\^2)", "square centimeters"),
    (r"cm(?:³|\^3)", "cubic centimeters"),
    (r"m(?:²|\^2)", "square meters"),
    (r"m(?:³|\^3)", "cubic meters"),
    (r"cm\b", "centimeters"),
    (r"mm\b", "millimeters"),
    (r"mg\b", "milligrams"),
    (r"mL\b", "milliliters"),
    (r"ml\b", "milliliters"),
    (r"kHz\b", "kilohertz"),
    (r"MHz\b", "megahertz"),
    (r"Hz\b", "hertz"),
    (r"kW\b", "kilowatts"),
    (r"kPa\b", "kilopascals"),
    (r"Pa\b", "pascals"),
    (r"°\s*C\b", "degrees Celsius"),
    (r"°\s*F\b", "degrees Fahrenheit"),
    (r"°", "degrees"),
    (r"%", "percent"),
    (r"Ω", "ohms"),
    (r"g\b", "grams"),
    (r"m\b", "meters"),
    (r"N\b", "newtons"),
    (r"J\b", "joules"),
    (r"W\b", "watts"),
    (r"V\b", "volts"),
    (r"A\b", "amperes"),
)

_ABBR_HI: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\be\.g\.?,?", re.IGNORECASE), "जैसे"),
    (re.compile(r"\bi\.e\.?,?", re.IGNORECASE), "अर्थात"),
    (re.compile(r"\betc\.", re.IGNORECASE), "आदि"),
    (re.compile(r"\bvs\.?(?=\s)", re.IGNORECASE), "बनाम"),
    (re.compile(r"\bDr\.", re.IGNORECASE), "डॉक्टर"),
    (re.compile(r"\bapprox\.?", re.IGNORECASE), "लगभग"),
    (re.compile(r"\bFig\.", re.IGNORECASE), "चित्र"),
    (re.compile(r"\bEq\.", re.IGNORECASE), "समीकरण"),
    (re.compile(r"\bpp?\.\s*(?=\d)", re.IGNORECASE), "पृष्ठ "),
)

_ABBR_EN: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\be\.g\.?,?", re.IGNORECASE), "for example,"),
    (re.compile(r"\bi\.e\.?,?", re.IGNORECASE), "that is,"),
    (re.compile(r"\betc\.", re.IGNORECASE), "etcetera"),
    (re.compile(r"\bvs\.?(?=\s)", re.IGNORECASE), "versus"),
    (re.compile(r"\bDr\.", re.IGNORECASE), "Doctor"),
    (re.compile(r"\bMr\.", re.IGNORECASE), "Mister"),
    (re.compile(r"\bMrs\.", re.IGNORECASE), "Misses"),
    (re.compile(r"\bapprox\.?", re.IGNORECASE), "approximately"),
    (re.compile(r"\bFig\.", re.IGNORECASE), "Figure"),
    (re.compile(r"\bEq\.", re.IGNORECASE), "Equation"),
    (re.compile(r"\bpp?\.\s*(?=\d)", re.IGNORECASE), "page "),
)

_MATH_SYMBOLS_HI: tuple[tuple[str, str], ...] = (
    ("×", " गुणा "),
    ("÷", " भाग "),
    ("≈", " लगभग बराबर "),
    ("≠", " बराबर नहीं "),
    ("≤", " से छोटा या बराबर "),
    ("≥", " से बड़ा या बराबर "),
    ("±", " प्लस या माइनस "),
    ("=", " बराबर "),
    ("√", " वर्गमूल "),
    ("π", " पाई "),
    ("∞", " अनंत "),
    ("→", " से बनता है "),
    ("½", " आधा "),
    ("¼", " एक चौथाई "),
    ("¾", " तीन चौथाई "),
    ("⅓", " एक तिहाई "),
    ("⅔", " दो तिहाई "),
    ("²", " वर्ग "),
    ("³", " घन "),
)

_MATH_SYMBOLS_EN: tuple[tuple[str, str], ...] = (
    ("×", " times "),
    ("÷", " divided by "),
    ("≈", " approximately equals "),
    ("≠", " is not equal to "),
    ("≤", " less than or equal to "),
    ("≥", " greater than or equal to "),
    ("±", " plus or minus "),
    ("=", " equals "),
    ("√", " square root of "),
    ("π", " pi "),
    ("∞", " infinity "),
    ("→", " gives "),
    ("½", " one half "),
    ("¼", " one fourth "),
    ("¾", " three fourths "),
    ("⅓", " one third "),
    ("⅔", " two thirds "),
    ("²", " squared "),
    ("³", " cubed "),
)

_NUMERIC_FRACTIONS_HI = {
    "1/2": "आधा",
    "1/3": "एक तिहाई",
    "2/3": "दो तिहाई",
    "1/4": "एक चौथाई",
    "3/4": "तीन चौथाई",
}
_NUMERIC_FRACTIONS_EN = {
    "1/2": "one half",
    "1/3": "one third",
    "2/3": "two thirds",
    "1/4": "one fourth",
    "3/4": "three fourths",
}

_HI_ANCHOR_WORDS = frozenset({
    "hai", "hain", "aur", "kaise", "samajhte", "samjhe", "samjhenge", "karta", "karte", "karti",
    "hota", "hote", "hoti", "nahi", "nahin", "kyunki", "kyuki", "isliye", "apna", "apne", "apni",
    "mein", "kya", "hum", "aap", "bahut", "barabar", "chalo", "paudhe", "namaste", "bachchon",
})


def _clean_unicode_and_punct(text: str) -> str:
    s = (text or "").replace("\u200b", "").replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
    s = s.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    s = s.replace("–", " - ").replace("—", ", ")
    # Collapse noisy repeated punctuation while preserving natural pauses
    s = re.sub(r"\.{3,}", ". ", s)
    s = re.sub(r"[!]{2,}", "!", s)
    s = re.sub(r"[?]{2,}", "?", s)
    s = re.sub(r"([।,!?])\s*\1+", r"\1", s)
    # Keep space after Devanagari danda / punctuation for cleaner prosody pauses
    s = re.sub(r"([।!?])(?=\S)", r"\1 ", s)
    return re.sub(r"\s+", " ", s).strip()


def expand_math_and_units(text: str, language: str = "en") -> str:
    """Expand chemical formulas, units, abbreviations, and math symbols for clear TTS."""
    is_indic = (language or "en").lower().strip() in {"hi", "hinglish", "mr"}
    s = text

    # 1. Chemical formulas first so symbols like CO₂ / H₂O are spoken cleanly
    for pat, repl in _CHEM_FORMULAS:
        s = pat.sub(repl, s)

    # 2. Compound units (before individual unit rules strip / or superscripts)
    compound = _COMPOUND_UNITS_HI if is_indic else _COMPOUND_UNITS_EN
    for pat, repl in compound:
        s = pat.sub(repl, s)

    # 3. Common abbreviations
    abbrs = _ABBR_HI if is_indic else _ABBR_EN
    for pat, repl in abbrs:
        s = pat.sub(repl, s)

    # 4. Number-anchored simple units (never alters standalone variables like F = m × a)
    units = _UNIT_MAP_HI if is_indic else _UNIT_MAP_EN
    for unit_pat, spoken in units:
        s = re.sub(rf"(\d+(?:\.\d+)?)\s*{unit_pat}", rf"\1 {spoken}", s)

    # 5. Simple standalone numeric fractions (avoids dates like 12/05/2025)
    frac_map = _NUMERIC_FRACTIONS_HI if is_indic else _NUMERIC_FRACTIONS_EN
    for frac, spoken in frac_map.items():
        s = re.sub(rf"(?<![\d/]){re.escape(frac)}(?![\d/])", spoken, s)

    # 6. ASCII caret powers & arrow
    if is_indic:
        s = re.sub(r"\^2\b", " वर्ग ", s)
        s = re.sub(r"\^3\b", " घन ", s)
        s = re.sub(r"\s*->\s*", " से बनता है ", s)
    else:
        s = re.sub(r"\^2\b", " squared ", s)
        s = re.sub(r"\^3\b", " cubed ", s)
        s = re.sub(r"\s*->\s*", " gives ", s)

    # 7. Math symbols
    symbols = _MATH_SYMBOLS_HI if is_indic else _MATH_SYMBOLS_EN
    for sym, spoken in symbols:
        if sym in s:
            s = s.replace(sym, spoken)

    # Fix spacing before Hindi/English punctuation after expansions
    s = re.sub(r"\s+([।,.!?;:])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def _looks_like_romanized_hindi(text: str) -> bool:
    if _DEVANAGARI_RE.search(text):
        return False
    words = [w.lower() for w in _LATIN_WORD_RE.findall(text)]
    hits = sum(1 for w in words if w in _HI_ANCHOR_WORDS)
    return hits >= 3


def transliterate_hinglish_for_tts(text: str) -> str:
    """Convert Romanized Hindi words to Devanagari while keeping English terms intact."""
    tokens = _TOKEN_RE.findall(text)
    if not tokens:
        return text

    # Track word token indices (ignoring whitespace/punctuation)
    word_positions = [
        i for i, tok in enumerate(tokens) if _LATIN_WORD_RE.fullmatch(tok) or _DEVANAGARI_RE.search(tok)
    ]
    out = list(tokens)
    mapped_hindi: dict[int, bool] = {}

    # Pass 1: unconditional unambiguous Hindi lexicon & existing Devanagari tokens
    for pos in word_positions:
        tok = tokens[pos]
        if _DEVANAGARI_RE.search(tok):
            mapped_hindi[pos] = True
            continue
        low = tok.lower()
        # Preserve all-caps acronyms (SI, DNA, ATP, CBSE, etc.)
        if len(tok) >= 2 and tok.isupper():
            mapped_hindi[pos] = False
            continue
        if low in _ROMAN_HI_LEXICON:
            out[pos] = _ROMAN_HI_LEXICON[low]
            mapped_hindi[pos] = True
        else:
            mapped_hindi[pos] = False

    # Pass 2: context-guarded short ambiguous words (to, me, is, do) and ki (कि vs की)
    for idx_in_list, pos in enumerate(word_positions):
        tok = tokens[pos]
        low = tok.lower()
        prev_pos = word_positions[idx_in_list - 1] if idx_in_list > 0 else None
        prev_low = tokens[prev_pos].lower() if prev_pos is not None else ""
        if low == "ki" and prev_low in _HI_VERBS_BEFORE_KI_CONJ:
            out[pos] = "कि"
            continue
        if low not in _AMBIGUOUS_HI_MAP or mapped_hindi.get(pos):
            continue
        if tok.isupper():
            continue

        next_pos = word_positions[idx_in_list + 1] if idx_in_list + 1 < len(word_positions) else None
        prev_is_hi = mapped_hindi.get(prev_pos, False) if prev_pos is not None else False
        next_is_hi = mapped_hindi.get(next_pos, False) if next_pos is not None else False

        if low == "to":
            if (prev_is_hi or next_is_hi) and prev_low not in _EN_BEFORE_TO:
                out[pos] = _AMBIGUOUS_HI_MAP[low]
                mapped_hindi[pos] = True
        elif low == "me":
            if (prev_is_hi or next_is_hi) and prev_low not in _EN_BEFORE_ME:
                out[pos] = _AMBIGUOUS_HI_MAP[low]
                mapped_hindi[pos] = True
        elif low == "do":
            if (prev_is_hi or next_is_hi) and prev_low not in _EN_BEFORE_DO:
                out[pos] = _AMBIGUOUS_HI_MAP[low]
                mapped_hindi[pos] = True
        elif low == "is":
            if next_is_hi and prev_low not in _EN_BEFORE_IS and not prev_is_hi:
                # e.g., "is process mein" has next word English, so also check next+1
                out[pos] = _AMBIGUOUS_HI_MAP[low]
                mapped_hindi[pos] = True
            elif prev_low not in _EN_BEFORE_IS and idx_in_list + 2 < len(word_positions):
                next2_pos = word_positions[idx_in_list + 2]
                if mapped_hindi.get(next2_pos, False) and prev_is_hi:
                    out[pos] = _AMBIGUOUS_HI_MAP[low]
                    mapped_hindi[pos] = True

    return "".join(out)


def normalize_text_for_tts(text: str, language: str = "en") -> str:
    """Normalize text for natural Mithi TTS pronunciation without altering display captions."""
    lang = (language or "en").lower().strip()
    cleaned = _clean_unicode_and_punct(text)
    if not cleaned:
        return ""

    expanded = expand_math_and_units(cleaned, language=lang)

    if lang == "hinglish" or (lang == "hi" and _looks_like_romanized_hindi(expanded)):
        expanded = transliterate_hinglish_for_tts(expanded)

    # Collapse spaces introduced by symbol replacements
    expanded = re.sub(r"\s+([।,.!?;:])", r"\1", expanded)
    return re.sub(r"\s+", " ", expanded).strip()
