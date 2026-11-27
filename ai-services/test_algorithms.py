from algorithms import PhraseMatcher, edit_distance
from sms_model import train, classify
from train_sms import read_rows, split_rows, evaluate

def test_overlaps_and_boundaries():
    matcher = PhraseMatcher(["gift card", "card", "act now"])
    assert matcher.find("GIFT CARD; act now!") == {"gift card", "card", "act now"}
    assert matcher.find("postcard") == set()
    assert matcher.find("ＧＩＦＴ CARD") == {"gift card", "card"}

def test_distance():
    assert edit_distance("kitten", "sitting") == 3
    assert edit_distance("", "abc") == 3
    assert edit_distance("same", "same") == 0

def test_model_fixture_not_real_evaluation():
    rows = [("spam", "claim prize now"), ("spam", "claim prize"),
            ("ham", "meeting lunch today"), ("ham", "meeting lunch")]
    model = train(rows)
    assert classify(model, "claim prize")["score"] > 50
    assert classify(model, "meeting lunch")["score"] < 50
    assert classify(model, "unknownword") is None
    report = evaluate(model, [("spam", "claim prize"), ("ham", "unknownword")])
    assert report["coverage"] == 0.5

def test_dedup_split(tmp_path):
    file = tmp_path / "sms.tsv"
    file.write_text("ham\tHello world\nham\t HELLO WORLD \nham\tmeet today\nspam\tclaim prize\nspam\twin cash\nspam\tconflict\nham\tconflict\n")
    rows = read_rows(file)
    assert len(rows) == 4
    a, b = split_rows(rows)
    assert not set(a) & set(b)
    assert {label for label, _ in a} == {"ham", "spam"}
    assert {label for label, _ in b} == {"ham", "spam"}
