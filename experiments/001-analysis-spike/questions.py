"""Pick the questions to ask right after recording.

Takes question candidates from file comparison (out/analysis.json) and from the vision model
(verified part of out/llm/response.json), then:
  1. merges look-alike questions ("is there a fixed list?" for several categories) into one
  2. scores each by what its answer affects (weights in config.yaml), not by the model's say-so
  3. asks the top N (the cap in config.yaml) and defers the rest, with the reason

Writes out/questions.json and out/questions.md.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
from paths import FIX, OUT  # noqa: E402
ALWAYS = ["모르겠어요 / 다른 사람 확인 필요", "직접 입력"]
IMPACT_LABEL = {"scope": "범위·주기", "data_rule": "데이터 규칙", "exception": "예외 처리",
                "output_delivery": "결과 전달", "input_source": "입력 출처", "other": "기타"}


def merge_lookups(qs: list[dict]) -> list[dict]:
    """Several 'is there a fixed list for category X?' questions -> one question."""
    lookups = [q for q in qs if q.get("group") == "lookup"]
    if len(lookups) < 2:
        return qs
    rest = [q for q in qs if q.get("group") != "lookup"]
    lines = " / ".join(f"{q['category']}: {', '.join(q['values'])}" for q in lookups)
    merged = {**lookups[0],
              "rule": ", ".join(q["rule"] for q in lookups),
              "rows": sum(q["rows"] for q in lookups),
              "text": f"다음 분류는 정해진 목록(고객·거래처 등)이 있나요? {lines}",
              "merged": len(lookups)}
    for k in ("category", "values"):
        merged.pop(k, None)
    return rest + [merged]


def score(q: dict, weights: dict) -> tuple[float, str]:
    impact = q.get("impact") if q.get("impact") in weights else "other"
    s, why = float(weights[impact]), IMPACT_LABEL[impact]
    if impact == "data_rule" and q.get("rows") and q.get("out_rows"):
        share = q["rows"] / q["out_rows"]
        s += weights["data_rule_per_share"] * share
        why += f", 결과 {q['rows']}/{q['out_rows']}행에 영향"
    return s, why


def pick(file_qs: list[dict], screen_qs: list[dict], cap: int, weights: dict):
    qs = merge_lookups([{**q, "from": "file"} for q in file_qs])
    qs += [{**q, "from": "screen"} for q in screen_qs]
    seen, unique = set(), []
    for q in qs:
        key = q["text"].strip()
        if key not in seen:
            seen.add(key)
            unique.append(q)
    for q in unique:
        q["score"], q["why"] = score(q, weights)
        q["options"] = [o for o in q.get("options", []) if o not in ALWAYS] + ALWAYS
    # a screen question on the same topic as a file question: the file one has real rows behind it
    file_kinds = {q.get("impact") for q in unique if q["from"] == "file"} - {"data_rule", None}
    covered = [q for q in unique if q["from"] == "screen" and q.get("impact") in file_kinds]
    for q in covered:
        q["why"] += ", 파일 비교 질문과 같은 주제"
    unique = [q for q in unique if q not in covered]
    unique.sort(key=lambda q: -q["score"])
    return unique[:cap], unique[cap:] + covered


def main():
    cfg = yaml.safe_load((HERE / "config.yaml").read_text(encoding="utf-8"))["analysis"]["questions"]
    analysis = json.loads((OUT / "analysis.json").read_text(encoding="utf-8"))
    resp_path = OUT / "llm" / "response.json"
    screen = []
    if resp_path.exists():
        screen = json.loads(resp_path.read_text(encoding="utf-8")).get("verified", {}).get("kept", {}).get("questions", [])
    else:
        print("no vision response yet: using file questions only")

    asked, deferred = pick(analysis["question_candidates"], screen, cfg["max_per_session"], cfg["priority"])
    (OUT / "questions.json").write_text(json.dumps({"asked": asked, "deferred": deferred}, ensure_ascii=False, indent=2),
                                        encoding="utf-8")

    md = [f"# 녹화 직후 질문 ({len(asked)}개, 상한 {cfg['max_per_session']})", ""]
    for i, q in enumerate(asked, 1):
        where = f"{q['at']} 화면" if q.get("at") else f"파일 비교 {q['rule']}"
        md += [f"**Q{i}.** {q['text']}", "", f"_{where} · {q['why']} · 점수 {q['score']:.0f}_", ""]
        md += [f"- ○ {o}" for o in q["options"]] + [""]
    if deferred:
        md += ["## 미룬 질문 (상한 초과 또는 같은 주제, 명세에 '추론됨'으로 남음)", ""]
        md += [f"- {q['text']} _({q['why']} · 점수 {q['score']:.0f})_" for q in deferred]
    (OUT / "questions.md").write_text("\n".join(md), encoding="utf-8")

    sys.stdout.reconfigure(encoding="utf-8")
    print(f"asked {len(asked)} | deferred {len(deferred)} (cap {cfg['max_per_session']})")
    for i, q in enumerate(asked, 1):
        print(f"  Q{i} [{q['score']:.0f} {q['why']}] {q['text']}")
    for q in deferred:
        print(f"  -- [{q['score']:.0f} {q['why']}] {q['text']}")


if __name__ == "__main__":
    main()
