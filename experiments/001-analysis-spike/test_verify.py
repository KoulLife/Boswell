"""python -m pytest test_verify.py  (or: python test_verify.py)"""

from verify import durations_in, verify

SCENES = [
    {"t": 0.0, "dwell": 40.0},
    {"t": 90.0, "dwell": 15.0},
    {"t": 270.0, "dwell": 319.5},
    {"t": 589.5, "dwell": 0.5},
    {"t": 780.0, "dwell": 29.5},
]


def run(parsed):
    return verify(parsed, SCENES)


def test_durations_in():
    assert durations_in("구분을 입력한다 (5분 19초)") == [("5분 19초", 319)]
    assert durations_in("13분 58초간 이어진다") == [("13분 58초", 838)]
    assert durations_in("(05:19) 동안") == [("(05:19)", 319)]
    assert durations_in("15초 머묾") == [("15초", 15)]
    assert durations_in("2026-12-17 거래, 50개 중 42개") == []


def test_real_scene_and_true_duration_are_kept():
    v = run({"steps": [{"n": 1, "step": "구분을 입력한다 (5분 19초)", "evidence": ["04:30", "09:49"]}]})
    assert len(v["kept"]["steps"]) == 1 and not v["rejected"]


def test_made_up_timestamp_is_rejected():
    v = run({"scenes": [{"t": "05:00"}], "questions": [{"at": "07:07", "text": "?"}],
             "steps": [{"n": 1, "step": "x", "evidence": ["06:00"]}]})
    assert not v["kept"]["scenes"] and not v["kept"]["questions"] and not v["kept"]["steps"]
    assert len(v["rejected"]) == 3


def test_wrong_duration_keeps_the_step_but_flags_the_time():
    v = run({"steps": [{"n": 1, "step": "구분을 입력한다 (9분 10초)", "evidence": ["04:30"]}]})
    st = v["kept"]["steps"][0]
    assert st["duration_unverified"] == ["9분 10초"] and not v["rejected"]
    assert "시간이 실제와 다름" in v["warnings"][0]["why"]


def test_duration_over_back_to_back_scenes_is_accepted():
    # a screen split by a marker: 5s + 1m55s = 2m, as in the expense run
    scenes = [{"t": 345.0, "dwell": 5.0}, {"t": 350.0, "dwell": 115.0}, {"t": 465.0, "dwell": 60.0}]
    v = verify({"steps": [{"n": 1, "step": "한도를 적용한다. 약 2분 걸린다.", "evidence": ["05:45", "05:50", "07:45"]}]}, scenes)
    assert "duration_unverified" not in v["kept"]["steps"][0] and not v["warnings"]


def test_partly_wrong_evidence_is_trimmed_not_dropped():
    v = run({"steps": [{"n": 1, "step": "x", "evidence": ["01:30", "08:88"]}]})
    assert v["kept"]["steps"][0]["evidence"] == ["01:30"] and v["warnings"]


def test_noise_that_is_also_a_step_is_rejected_with_all_reasons():
    v = run({"steps": [{"n": 1, "step": "저장한다", "evidence": ["13:00"]}],
             "noise": [{"t": "13:00", "why": "13분 58초간 이어진다"}, {"t": "01:30", "why": "대출 메뉴, 15초"}]})
    assert [n["t"] for n in v["kept"]["noise"]] == ["01:30"]
    why = v["rejected"][0]["why"]
    assert "모순" in why and "시간이 실제와 다름" in why


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
