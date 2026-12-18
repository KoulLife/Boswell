"""python -m pytest test_questions.py  (or: python test_questions.py)"""

from questions import ALWAYS, pick

W = {"scope": 100, "exception": 60, "data_rule": 50, "data_rule_per_share": 50,
     "output_delivery": 30, "input_source": 20, "other": 10}


def lookup(rule, cat, rows):
    return {"rule": rule, "impact": "data_rule", "rows": rows, "out_rows": 40, "group": "lookup",
            "category": cat, "values": ["a", "b"], "text": f"{cat} list?", "options": ["yes"]}


def test_lookups_merge_into_one_question():
    asked, _ = pick([lookup("R1", "매출", 10), lookup("R2", "거래처", 10)], [], 5, W)
    assert len(asked) == 1 and asked[0]["merged"] == 2 and asked[0]["rows"] == 20
    assert "매출" in asked[0]["text"] and "거래처" in asked[0]["text"]


def test_order_follows_impact_not_model_claims():
    screen = [{"at": "01:00", "text": "delivery?", "impact": "output_delivery", "blocking": True},
              {"at": "02:00", "text": "period?", "impact": "scope", "blocking": False}]
    asked, _ = pick([], screen, 5, W)
    assert [q["text"] for q in asked] == ["period?", "delivery?"]


def test_bigger_data_rule_ranks_higher():
    small = {"rule": "R1", "impact": "data_rule", "rows": 2, "out_rows": 40, "text": "small", "options": []}
    big = {"rule": "R2", "impact": "data_rule", "rows": 30, "out_rows": 40, "text": "big", "options": []}
    asked, _ = pick([small, big], [], 5, W)
    assert [q["text"] for q in asked] == ["big", "small"]


def test_cap_defers_the_rest_and_unknown_impact_counts_as_other():
    screen = [{"at": "00:10", "text": f"q{i}", "impact": "scope"} for i in range(3)]
    screen.append({"at": "00:20", "text": "odd", "impact": "made-up"})
    asked, deferred = pick([], screen, 3, W)
    assert len(asked) == 3 and [q["text"] for q in deferred] == ["odd"] and deferred[0]["score"] == 10


def test_duplicates_dropped_and_always_options_added_once():
    q = {"at": "00:10", "text": "same?", "impact": "scope", "options": ["x", ALWAYS[0]]}
    asked, _ = pick([], [q, dict(q)], 5, W)
    assert len(asked) == 1 and asked[0]["options"] == ["x"] + ALWAYS


def test_screen_question_on_a_file_question_topic_is_deferred():
    file_q = {"rule": "R1", "impact": "input_source", "rows": 4, "out_rows": 35, "text": "where did the 4 rows come from?", "options": []}
    screen = [{"at": "00:05", "text": "where does the input usually come from?", "impact": "input_source"},
              {"at": "00:10", "text": "who gets the file?", "impact": "output_delivery"},
              {"at": "00:20", "text": "where is it kept?", "impact": "output_delivery"}]
    asked, deferred = pick([file_q], screen, 5, W)
    assert [q["text"] for q in deferred] == ["where does the input usually come from?"]
    assert len(asked) == 3  # two screen questions of the same kind stay: no file question covers them


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
