import re
import string

from app import langs

PLACEHOLDER = re.compile(r"\{(\w+)\}")


def test_every_language_has_every_reply_with_the_same_placeholders():
    base = langs.M["en"]
    for code in langs.LANG_CODES:
        pack = langs.M[code]
        assert set(pack) == set(base), f"{code}: keys differ {set(pack) ^ set(base)}"
        for key, text in pack.items():
            assert set(PLACEHOLDER.findall(text)) == set(PLACEHOLDER.findall(base[key])), f"{code}.{key}"


def test_non_english_replies_contain_no_latin_text_because_indic_voices_skip_it():
    for code in langs.LANG_CODES:
        if code == "en":
            continue
        for key, text in langs.M[code].items():
            stripped = PLACEHOLDER.sub("", text)
            assert not any(ch in string.ascii_letters for ch in stripped), f"{code}.{key}: {text}"


def test_names_exist_for_every_language():
    for grain, names in langs.GRAIN_NAMES.items():
        assert set(names) == set(langs.LANG_CODES), grain
    assert set(langs.UNIT_NAMES) == set(langs.JOINERS) == set(langs.LANG_CODES)
    for code in langs.LANG_CODES:
        assert langs.view_label(code, "ledger")
        assert langs.LANGS[code]["voice"].endswith("Neural")


def test_item_descriptions_pair_each_quantity_with_its_grain():
    items = [{"commodity": "rice", "quantity": 15}, {"commodity": "wheat", "quantity": 7.5}]
    assert langs.describe_items("en", items) == "15 kilograms of rice and 7.5 kilograms of wheat"
    assert langs.describe_items("mr", items) == "15 किलो तांदूळ आणि 7.5 किलो गहू"
    assert langs.describe_items("ta", items) == "15 கிலோ அரிசி, 7.5 கிலோ கோதுமை".replace(", ", " மற்றும் ")
