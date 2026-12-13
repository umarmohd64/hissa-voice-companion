import pytest

from app import kb, rules
from app.rules import parse, yes_no


def items(p):
    return {i["commodity"]: i["quantity"] for i in p.items}


@pytest.mark.parametrize("text", [
    "I collected 15 kgs of rice and 5 kgs of wheat today.",
    "wheat 5 kg and rice 15 kg collected",
    "I got rice 15 kg, wheat 5 kg",
    "I received fifteen kilos of rice and five kilos of wheat",
    "आज मैं 15 किलो चावल और 5 किलो गेहूं लिया।",
    "मैंने 5 किलो गेहूँ और 15 किलो चावल लिया",
    "पंद्रह किलो चावल और पांच किलो गेहूं मिला",
    "आज हम 15 किलो चावल आ 5 किलो गेहूँ लेनी",
    "आज मी 15 किलो तांदूळ आणि 5 किलो गहू घेतले",
    "मला गहू 5 किलो आणि तांदूळ 15 किलो मिळाले",
    "आज मैंने १५ किलो चावल और ५ किलो गेहूं लिया",
    "મેં આજે 15 કિલો ચોખા અને 5 કિલો ઘઉં લીધા",
    "আজ আমি 15 কেজি চাল আর 5 কেজি গম নিয়েছি",
    "இன்று நான் 15 கிலோ அரிசியும் 5 கிலோ கோதுமையும் வாங்கினேன்",
    "ఈరోజు నేను 15 కిలోల బియ్యం 5 కిలోల గోధుమలు తీసుకున్నాను",
])
def test_two_items_keep_their_own_quantities(text):
    p = parse(text)
    assert p.intent == "record", text
    assert items(p) == {"rice": 15, "wheat": 5}


def test_grams_native_digits_and_new_grains():
    assert items(parse("I got 500 grams of sugar")) == {"sugar": 0.5}
    assert items(parse("मुझे १० किलो बाजरा और 2 किलो दाल मिली")) == {"millet": 10, "dal": 2}
    assert items(parse("मैंने डेढ़ किलो चीनी ली")) == {"sugar": 1.5}


def test_latin_number_words_need_a_unit():
    assert items(parse("do kilo chawal liya")) == {"rice": 2}
    assert parse("how much rice do we have left").intent == "balance"


def test_unclear_collections_ask_instead_of_guessing():
    assert parse("I collected 15 kg rice and 5 kg").status == "need_each"
    assert parse("I collected 15 kg of rice and wheat").status == "need_qty"
    assert parse("मैंने 8 किलो लिया").status == "need_grain"
    assert parse("I collected 500 kg of rice and 5 kg of wheat").status == "bad_qty"
    two = parse("I collected 15 kg rice in Surat and 5 kg wheat in Ballia")
    assert two.status == "multi_loc"


def test_same_grain_twice_is_summed_and_places_and_dates_are_read():
    p = parse("I collected 5 kg rice and 3 kg rice yesterday in Surat")
    assert items(p) == {"rice": 8} and p.location == "Surat" and p.date_offset == -1
    assert parse("मैंने परसों 5 किलो चावल लिया").date_offset == -2
    assert parse("कल सूरत में 5 किलो चावल लिया").location == "Surat"


def test_intents_without_numbers():
    cases = {
        "how much ration is left for us this month?": "balance",
        "हमारे परिवार का कितना राशन बाकी है?": "balance",
        "आमचे किती रेशन शिल्लक आहे?": "balance",
        "हमार परिवार के कतना राशन बाकी बा?": "balance",
        "what is our monthly quota": "entitlement",
        "कितना राशन मिलता है": "entitlement",
        "undo the last entry": "undo_last",
        "पिछला हटाओ": "undo_last",
        "the shopkeeper gave less ration": "problem",
        "दुकानदार ने कम दिया": "problem",
        "show recent entries": "history",
        "open the family": "navigate",
        "thank you": "thanks",
        "namaste": "greet",
        "what is onorc": "faq",
        "helpline number": "faq",
    }
    for text, intent in cases.items():
        assert parse(text, faq_match=kb.match).intent == intent, text
    assert parse("asdf qwer").intent == "unknown"


def test_correction_needs_an_explicit_cue():
    assert parse("actually it was 6 kg of rice").intent == "correct_last"
    assert parse("I collected 6 kg of rice").intent == "record"


def test_a_balance_question_that_mentions_a_quantity_is_not_a_collection():
    assert parse("how much of the 25 kg rice is left").intent == "balance"


def test_yes_no_is_token_based_and_safe():
    yes = ["yes", "हाँ", "हो", "ठीक है", "அவுனு" if False else "ஆம்", "అవును", "হ্যাঁ", "હા", "ok"]
    no = ["no", "नहीं", "ठीक नहीं है", "नको", "ના", "না", "இல்லை", "కాదు", "cancel"]
    assert all(yes_no(t) is True for t in yes)
    assert all(yes_no(t) is False for t in no)
    assert yes_no("maybe later") is None and yes_no("know") is None and yes_no("कितना") is None


def test_partial_answers_are_completed_by_a_follow_up():
    first = parse("I got 8 kilos")
    assert first.status == "need_grain"
    partial = {"items": first.items}
    done = rules.complete_partial(partial, rules.extract("rice"))
    assert done == ([{"commodity": "rice", "quantity": 8.0}], "ok")
    p2 = {"items": parse("I got rice and wheat").items}
    assert rules.complete_partial(p2, rules.extract("10 and 5"))[0] == [{"commodity": "rice", "quantity": 10.0}, {"commodity": "wheat", "quantity": 5.0}]
    assert rules.complete_partial(partial, rules.extract("what is the weather")) is None


def test_known_household_places_are_recognised():
    assert parse("5 kg rice at Rampur", known_places=["Rampur"]).location == "Rampur"
