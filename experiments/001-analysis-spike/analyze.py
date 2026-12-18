"""Boswell analysis spike: recording + files -> key scenes, rules, questions.

Usage:
  python analyze.py [fixture_dir]

Reads (never ground_truth.json):
  recording.mp4, markers.json, input/*.xlsx, output/*.xlsx, ../config.yaml

Writes ./out:
  keyframes/*.png       key scenes picked from the video
  analysis.json         everything below, machine-readable
  analysis.md           human-readable report (Korean)
  llm/prompt.md         the prompt package for the vision-model stage
"""

from __future__ import annotations

import json
import shutil
import sys
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
from paths import FIX, OUT  # noqa: E402


def mmss(t: float) -> str:
    t = int(t)
    return f"{t // 60:02d}:{t % 60:02d}"


# ------------------------------------------------------------------ ① key scenes

@dataclass
class Scene:
    t: float
    dwell: float = 0.0
    reasons: list[str] = field(default_factory=list)
    image: str = ""


def pick_scenes(video: Path, markers: list[dict], threshold: float, long_dwell: float) -> list[Scene]:
    # Look at 2 frames a second, small and gray; real recordings are 30fps at full size and won't fit in memory.
    cap = cv2.VideoCapture(str(video))
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 2
    fps = 2
    step = max(1, round(src_fps / fps))
    frames: list[tuple[float, np.ndarray]] = []
    i = 0
    while cap.grab():
        if i % step == 0:
            ok, frame = cap.retrieve()
            if not ok:
                break
            small = cv2.cvtColor(cv2.resize(frame, (320, 200)), cv2.COLOR_BGR2GRAY).astype(np.int16)
            frames.append((i / src_fps, small))
        i += 1
    cap.release()
    if not frames:
        sys.exit(f"could not read {video}")
    end = frames[-1][0]

    def change(a: np.ndarray, b: np.ndarray) -> float:
        # Largest change in any 40x25 block, so a local change (a menu, a filled column) still counts.
        d = np.abs(a - b).reshape(8, 25, 8, 40).mean(axis=(1, 3))
        return float(d.max())

    picked: dict[int, Scene] = {0: Scene(0.0, reasons=["start"])}
    last = frames[0][1]
    for idx, (t, small) in enumerate(frames[1:], start=1):
        diff = change(small, last)
        if diff >= threshold:
            prev = max(picked)
            if prev and idx - prev <= fps and all(r.startswith("screen change") for r in picked[prev].reasons):
                del picked[prev]  # still moving (window animation): keep only the settled frame
            picked[idx] = Scene(t, reasons=[f"screen change ({diff:.1f})"])
            last = small
    for m in markers:
        idx = min(range(len(frames)), key=lambda k: abs(frames[k][0] - m["t"]))
        picked.setdefault(idx, Scene(frames[idx][0])).reasons.append(f"marker: {m['text']}")
    # Long stays usually mean slow manual work: keep the end state too, small changes add up.
    order = sorted(picked) + [len(frames)]
    for a, b in zip(order, order[1:]):
        last = b - int(fps)  # 1s before the change: frames right at a cut can mix two screens
        if last <= a:
            continue
        if (b - a) / fps >= long_dwell:
            picked.setdefault(last, Scene(frames[last][0])).reasons.append("end of a long stay")
        elif (b - a) / fps >= 10 and change(frames[a][1], frames[last][1]) >= threshold / 2:
            # typing into cells is too small to count as a change, but it adds up over a stay
            picked.setdefault(last, Scene(frames[last][0])).reasons.append("end of a stay (changed gradually)")

    order = sorted(picked)
    kf = OUT / "keyframes"
    kf.mkdir(parents=True, exist_ok=True)
    scenes = []
    cap = cv2.VideoCapture(str(video))
    for n, idx in enumerate(order):
        sc = picked[idx]
        nxt = frames[order[n + 1]][0] if n + 1 < len(order) else end
        sc.dwell = nxt - sc.t
        name = f"{n:02d}_{mmss(sc.t).replace(':', '')}.png"
        cap.set(cv2.CAP_PROP_POS_MSEC, sc.t * 1000)
        ok, full = cap.read()
        if ok and full.shape[1] > 1600:  # keep images readable but not huge for the model
            full = cv2.resize(full, (1600, round(full.shape[0] * 1600 / full.shape[1])))
        cv2.imwrite(str(kf / name), full)
        sc.image = f"keyframes/{name}"
        scenes.append(sc)
    cap.release()
    return scenes


# ------------------------------------------------------------------ ③ file comparison

def load_tables(folder: Path) -> dict[str, pd.DataFrame]:
    tables = {}
    for f in sorted(folder.glob("*.xlsx")):
        for sheet, df in pd.read_excel(f, sheet_name=None).items():
            tables[f"{f.name}/{sheet}"] = df
    return tables


def norm(v):
    if isinstance(v, (pd.Timestamp, datetime)):
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, (int, np.integer)) or (isinstance(v, float) and float(v).is_integer()):
        return int(v)
    return str(v).strip()


def variants(series: pd.Series) -> dict[str, list]:
    """Ways an input column might show up in an output column."""
    vals = [norm(v) for v in series]
    out = {"as is": vals}
    if pd.api.types.is_datetime64_any_dtype(series):
        out["date only"] = [v[:10] for v in vals]
    return out


@dataclass
class Rule:
    id: str
    text: str
    kind: str                # filter / mapping / classify / formula / lookup
    source: str              # confirmed / observed / inferred
    evidence: list[str]
    question: dict | None = None


def map_columns(out_df: pd.DataFrame, inputs: dict[str, pd.DataFrame]):
    """For each output column, the input column whose values it reuses."""
    mapping = {}
    for oc in out_df.columns:
        ovals = {norm(v) for v in out_df[oc]} - {0, ""}
        if not ovals or out_df[oc].dtype.kind in "if" and len(ovals) < 3:
            continue
        best = None
        for tname, df in inputs.items():
            for ic in df.columns:
                for how, vals in variants(df[ic]).items():
                    score = len(ovals & set(vals)) / len(ovals)
                    if score >= 0.8 and (best is None or score > best[0]):
                        best = (score, tname, ic, how)
        if best:
            mapping[oc] = best
    return mapping


def find_filter(src: pd.DataFrame, kept_mask: pd.Series, skip: set[str]):
    for col in src.columns:
        if col in skip or src[col].dtype.kind not in "O":
            continue
        kept, dropped = set(src[col][kept_mask]), set(src[col][~kept_mask])
        if dropped and kept and not kept & dropped and len(kept) <= 3:
            return {"kind": "value", "col": col, "kept": sorted(kept), "dropped": sorted(dropped),
                    "counts": src[col][~kept_mask].value_counts().to_dict()}
    for col in src.columns:  # free text: dropped rows share a word no kept row has
        if col in skip or src[col].dtype.kind not in "O" or (~kept_mask).sum() == 0:
            continue
        text = src[col].fillna("").astype(str)
        word = common_part(list(text[~kept_mask]), list(text[kept_mask]))
        if word:
            return {"kind": "contains", "col": col, "word": word, "examples": sorted(set(text[~kept_mask]))}
    return None


def korean_numbers(text: str) -> set[int]:
    """Numbers written in a marker: 30,000 / 3만 / 3만원."""
    found = {int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?!\s*만)", text) if n.replace(",", "").isdigit()}
    found |= {int(n) * 10_000 for n in re.findall(r"(\d+)\s*만", text)}
    return found


def find_cap(src_vals: pd.Series, out_vals: pd.Series, src_rows: pd.DataFrame):
    """out = min(in, C) for rows where some column has one value, in as is elsewhere."""
    changed = src_vals != out_vals
    if not changed.any() or not (out_vals[changed] < src_vals[changed]).all() or out_vals[changed].nunique() != 1:
        return None
    cap = int(out_vals[changed].iloc[0])
    for col in src_rows.columns:
        if src_rows[col].dtype.kind != "O" or src_rows[col].nunique() > 10:
            continue
        vals = set(src_rows[col][changed])
        if len(vals) != 1:
            continue
        v = vals.pop()
        group = src_rows[col] == v
        if (src_vals[group & ~changed] <= cap).all() and not changed[~group].any():
            return {"cap": cap, "col": col, "value": v, "n": int(changed.sum()), "group_n": int(group.sum())}
    return None


def tokens(text: str) -> set[str]:
    return set(str(text).replace("(", " ").replace(")", " ").split())


def common_part(texts: list[str], others: list[str]) -> str | None:
    """A word, or part of one, that every text has and no other text has. Prefers words over numbers."""
    texts, others = [str(t) for t in texts], [str(o) for o in others]
    common = set.intersection(*(tokens(t) for t in texts)) if texts else set()
    cand = [w for w in common if not any(w in o for o in others)]
    if not cand:
        for w in sorted({w for t in texts for w in tokens(t)}, key=len, reverse=True):
            for k in range(len(w), 1, -1):
                for st in range(0, len(w) - k + 1):
                    sub = w[st:st + k]
                    if all(sub in t for t in texts) and not any(sub in o for o in others):
                        cand.append(sub)
                        break
                if cand:
                    break
            if cand:
                break
    return min(cand, key=lambda w: (any(ch.isdigit() for ch in w), -len(w))) if cand else None


def mine_categories(df: pd.DataFrame, cat_col: str, text_col: str, amount_cols: tuple[str, str]):
    """Explain each category value from a text column: keyword, closed list, or leftover."""
    results = []
    cats = df[cat_col].value_counts()
    dep_col, wd_col = amount_cols
    for cat, n in cats.items():
        rows = df[df[cat_col] == cat]
        others = df[df[cat_col] != cat]
        texts = [str(x) for x in rows[text_col]]
        direction = ""
        if dep_col and (rows[dep_col] > 0).all():
            direction = "입금"
        elif wd_col and (rows[wd_col] > 0).all():
            direction = "출금"
        best = common_part(texts, list(others[text_col]))
        uniq = sorted(set(texts))
        if best:
            results.append({"category": cat, "n": int(n), "kind": "keyword", "keyword": best,
                            "direction": direction, "examples": uniq[:4]})
        elif len(uniq) <= max(3, n // 3):
            results.append({"category": cat, "n": int(n), "kind": "list", "values": uniq,
                            "direction": direction})
        else:
            results.append({"category": cat, "n": int(n), "kind": "leftover", "examples": uniq[:6],
                            "direction": direction})
    return results


def check_aggregates(agg: pd.DataFrame, detail: pd.DataFrame | None, inputs: dict[str, pd.DataFrame],
                     detail_label: str = "상세 시트"):
    """Explain numeric columns of a summary table: sums of the detail table, lookups, formulas."""
    found = []
    key = next((c for c in agg.columns if agg[c].dtype.kind == "O" and agg[c].is_unique), None)
    if key is None:
        return key, found
    keys = list(agg[key])
    nums = [c for c in agg.columns if agg[c].dtype.kind in "if"]
    for ac in nums:
        target = list(agg[ac])
        if detail is not None:
            dkey = next((c for c in detail.columns if set(detail[c]) <= set(keys)), None)
            if dkey:
                if [int(detail.groupby(dkey).size().get(k, 0)) for k in keys] == target:
                    found.append({"column": ac, "how": f"{detail_label} 의 {key}별 행 수"})
                for dc in [c for c in detail.columns if detail[c].dtype.kind in "if"]:
                    s = detail.groupby(dkey)[dc].sum()
                    if [s.get(k, 0) for k in keys] == target:
                        found.append({"column": ac, "how": f"{detail_label} '{dc}'의 {key}별 합계"})
        for tname, df in inputs.items():
            ikey = next((c for c in df.columns if set(df[c]) == set(keys)), None)
            if not ikey:
                continue
            for ic in [c for c in df.columns if df[c].dtype.kind in "if"]:
                look = dict(zip(df[ikey], df[ic]))
                if [look.get(k) for k in keys] == target:
                    found.append({"column": ac, "how": f"{tname} 의 '{ic}' 값을 그대로 가져옴"})
    # a + d == b + c style equations; report each once, for the column nothing else explains
    explained = {f["column"] for f in found}
    seen = set()
    for a in nums:
        rest = [c for c in nums if c != a]
        for i, b in enumerate(rest):
            for c in rest[i + 1:]:
                for d in rest:
                    if d in (b, c) or not (agg[b] + agg[c] - agg[d] == agg[a]).all():
                        continue
                    sig = frozenset([frozenset([a, d]), frozenset([b, c])])
                    if sig in seen:
                        continue
                    terms = {a: f"{b} + {c} - {d}", d: f"{b} + {c} - {a}", b: f"{a} + {d} - {c}", c: f"{a} + {d} - {b}"}
                    target = next((t for t in (a, d, b, c) if t not in explained), a)
                    seen.add(sig)
                    found.append({"column": target, "how": terms[target]})
    return key, found


def compare_files(inputs, outputs, markers):
    rules: list[Rule] = []
    notes: list[str] = []
    rid = iter(f"R{i}" for i in range(1, 100))
    detail_name = None

    # the detail table: the biggest output table that reuses input columns; the others are summaries
    mapped = {o: map_columns(df, inputs) for o, df in outputs.items()}
    detail_name = max((o for o in outputs if mapped[o]), key=lambda o: len(outputs[o]), default=None)
    # rows appended to a table that is otherwise kept as is (same columns, every input row still there)
    appended = set()
    for oname, odf in outputs.items():
        for iname, idf in inputs.items():
            if list(idf.columns) != list(odf.columns) or len(odf) <= len(idf):
                continue
            key = lambda r: tuple(norm(r[c]) for c in idf.columns)
            in_keys = [key(r) for _, r in idf.iterrows()]
            out_keys = [key(r) for _, r in odf.iterrows()]
            if not set(in_keys) <= set(out_keys):
                continue
            new_rows = [k for k in out_keys if k not in set(in_keys)]
            appended.add(oname)
            notes.append(f"{iname} {len(idf)}행 → {oname} {len(odf)}행 (기존 행 그대로, 새 행 {len(new_rows)}개)")
            shown = [", ".join(str(v) for v in k) for k in new_rows[:5]]
            rules.append(Rule(next(rid), f"{oname}: 기존 {len(idf)}행은 그대로 두고 새 행 {len(new_rows)}개를 추가한다", "append", "observed",
                              ["새 행: " + " / ".join(shown)],
                              {"blocking": True, "at": None, "impact": "input_source", "rows": len(new_rows), "out_rows": len(odf),
                               "text": f"새로 적은 {len(new_rows)}건({shown[0]} 등)은 어디서 보고 옮기셨나요?",
                               "options": ["카드사 앱이나 문자", "영수증", "기억해서 직접 적음"]}))
            break
    if detail_name in appended:
        detail_name = None

    for oname, odf in outputs.items():
        if oname != detail_name:
            continue
        mapping = mapped[oname]
        src_name = max({m[1] for m in mapping.values()}, key=lambda t: sum(m[1] == t for m in mapping.values()))
        src = inputs[src_name]
        cols = {oc: m for oc, m in mapping.items() if m[1] == src_name}
        changed = {oc: m for oc, m in cols.items() if m[0] < 1}  # mostly copied, some values changed
        cols = {oc: m for oc, m in cols.items() if m[0] == 1}
        for oc, (score, _, ic, how) in cols.items():
            rules.append(Rule(next(rid), f"{oname} '{oc}' ← {src_name} '{ic}'" + (f" ({how})" if how != "as is" else ""),
                              "mapping", "observed", [f"값 일치 {score:.0%}"]))

        # row matching on the mapped columns -> which input rows were dropped
        def keyrow(row, use):
            return tuple(norm(row[c]) if h == "as is" else norm(row[c])[:10] for c, h in use)
        out_keys = {tuple(norm(r[oc]) for oc in cols) for _, r in odf.iterrows()}
        use = [(m[2], m[3]) for m in cols.values()]
        src_keys = src.apply(lambda r: keyrow(r, use), axis=1)
        kept_mask = src_keys.isin(out_keys)
        # line up each output row with its input row
        first = {}
        for i, k in src_keys.items():
            first.setdefault(k, i)
        pos = [first.get(tuple(norm(r[oc]) for oc in cols)) for _, r in odf.iterrows()]
        aligned = None if None in pos else src.loc[pos].reset_index(drop=True)
        notes.append(f"{src_name} {len(src)}행 → {oname} {len(odf)}행 (빠진 행 {int((~kept_mask).sum())}개)")
        f = find_filter(src, kept_mask, {m[2] for m in cols.values()})
        n_drop = int((~kept_mask).sum())
        if f:
            col = f["col"]
            if f["kind"] == "value":
                ev = [f"빠진 {n_drop}행의 '{col}': " + ", ".join(f"{k} {v}" for k, v in f["counts"].items()),
                      f"남은 행은 모두 '{col}' = {', '.join(f['kept'])}"]
                text = f"'{col}'이(가) {', '.join(f['kept'])}인 행만 반영한다"
                words = f["kept"] + f["dropped"]
                ask = f"'{col}'이(가) {', '.join(f['dropped'])}인 행을 빼셨는데, 이유가 뭔가요?"
                opts = [f"'{', '.join(f['kept'])}'인 건만 넣는다", "이번만 예외였다"]
            else:
                ev = [f"빠진 {n_drop}행의 '{col}': " + ", ".join(f["examples"]), f"남은 행의 '{col}'에는 \"{f['word']}\"이(가) 없음"]
                text = f"'{col}'에 \"{f['word']}\"이(가) 들어간 행은 뺀다"
                words = [f["word"]]
                ask = f"'{col}'에 \"{f['word']}\"이(가) 들어간 {n_drop}행({', '.join(f['examples'])})을 빼셨는데, 이유가 뭔가요?"
                opts = [f"'{f['word']}'이(가) 들어간 건은 항상 뺀다", "이번만 예외였다"]
            src_tag, q = "inferred", None
            hit = [m for m in markers if any(w in m["text"] for w in words)]
            if hit:
                src_tag = "confirmed"
                ev.append(f"마커 {mmss(hit[0]['t'])}: \"{hit[0]['text']}\"")
            else:
                q = {"blocking": True, "at": None, "impact": "data_rule", "rows": n_drop, "out_rows": len(odf),
                     "text": ask, "options": opts}
            rules.append(Rule(next(rid), text, "filter", src_tag, ev, q))

        explained = set(cols)
        # partly changed columns: a cap (min(value, C)) for one group of rows?
        for oc, (score, _, ic, how) in changed.items():
            if aligned is None:
                continue
            explained.add(oc)
            cap = find_cap(aligned[ic].map(norm), odf[oc].map(norm), aligned)
            if cap:
                hit = [m for m in markers if cap["cap"] in korean_numbers(m["text"])]
                ev = [f"'{cap['col']}' = {cap['value']}인 {cap['group_n']}행 중 {cap['n']}행이 {cap['cap']:,}로 줄어듦, 나머지는 그대로"]
                if hit:
                    ev.append(f"마커 {mmss(hit[0]['t'])}: \"{hit[0]['text']}\"")
                rules.append(Rule(next(rid), f"'{oc}' = '{cap['col']}'이(가) {cap['value']}이면 min('{ic}', {cap['cap']:,}), 아니면 '{ic}' 그대로",
                                  "transform", "confirmed" if hit else "observed", ev))
            else:
                diff = int((aligned[ic].map(norm) != odf[oc].map(norm)).sum())
                rules.append(Rule(next(rid), f"'{oc}'은(는) 대부분 '{ic}'와 같지만 {diff}행은 다름", "transform", "inferred",
                                  [f"값 일치 {score:.0%}"],
                                  {"blocking": True, "at": None, "impact": "data_rule", "rows": diff, "out_rows": len(odf),
                                   "text": f"'{oc}'이(가) '{ic}'와 다른 {diff}행이 있어요. 어떤 기준으로 바꾸셨나요?",
                                   "options": ["정해진 계산식이 있다", "건별로 판단했다"]}))

        # columns looked up through another input file (a code table)
        for oc in odf.columns:
            if oc in explained or aligned is None or odf[oc].dtype.kind != "O":
                continue
            target = list(odf[oc].map(norm))
            for tname, tdf in inputs.items():
                if tname == src_name:
                    continue
                for k in tdf.columns:
                    if not tdf[k].is_unique:
                        continue
                    for v in [c for c in tdf.columns if c != k]:
                        look = dict(zip(tdf[k].map(norm), tdf[v].map(norm)))
                        for sc in aligned.columns:
                            if [look.get(x) for x in aligned[sc].map(norm)] == target:
                                rules.append(Rule(next(rid), f"'{oc}' = {tname} 에서 '{sc}'로 찾은 '{v}'", "lookup_join", "observed",
                                                  [f"{len(odf)}행 모두 일치"]))
                                explained.add(oc)
                                break
                        if oc in explained:
                            break
                    if oc in explained:
                        break
                if oc in explained:
                    break

        # output columns that don't come from the input -> derived categories
        text_col = next((oc for oc in cols if odf[oc].dtype.kind == "O" and odf[oc].nunique() > 10), None)
        dep = next((oc for oc in odf.columns if "입금" in str(oc)), None)
        wd = next((oc for oc in odf.columns if "출금" in str(oc)), None)
        for oc in odf.columns:
            if oc in mapping or oc in explained or odf[oc].dtype.kind != "O" or not 1 < odf[oc].nunique() <= 10 or not text_col:
                continue
            for c in mine_categories(odf, oc, text_col, (dep, wd)):
                d = f" ({c['direction']})" if c["direction"] else ""
                if c["kind"] == "keyword":
                    rules.append(Rule(next(rid), f"'{text_col}'에 \"{c['keyword']}\"가 있으면 '{oc}' = {c['category']}{d}",
                                      "classify", "observed", [f"{c['n']}행 모두 일치, 다른 분류에는 없음"]))
                elif c["kind"] == "list":
                    rules.append(Rule(next(rid), f"'{text_col}'가 [{', '.join(c['values'])}] 중 하나면 '{oc}' = {c['category']}{d}",
                                      "lookup", "inferred", [f"{c['n']}행, 서로 다른 값 {len(c['values'])}개"],
                                      {"blocking": True, "at": None, "impact": "data_rule",
                                       "rows": c["n"], "out_rows": len(odf),
                                       "group": "lookup", "category": c["category"], "values": c["values"],
                                       "text": f"'{c['category']}'로 분류한 {', '.join(c['values'])}은(는) 정해진 목록이 있나요?",
                                       "options": ["정해진 목록이 있다 (파일로 첨부)", "이번에 나온 것만 해당", "목록은 없고 그때그때 판단한다"]}))
                else:
                    rules.append(Rule(next(rid), f"위 분류에 해당하지 않는 {c['direction'] or '거래'}은(는) '{oc}' = {c['category']}",
                                      "classify", "inferred", [f"{c['n']}행, 공통점 없음: " + ", ".join(c["examples"])],
                                      {"blocking": True, "at": None, "impact": "data_rule",
                                       "rows": c["n"], "out_rows": len(odf),
                                       "text": f"{', '.join(c['examples'][:4])} 같은 {c['direction'] or '거래'}을 '{c['category']}'(으)로 분류하셨어요. 기준이 뭔가요?",
                                       "options": [f"다른 분류에 해당하지 않는 {c['direction'] or '거래'}은 모두 {c['category']}",
                                                   "입금자를 확인할 수 없으면 " + c["category"]]}))

    for oname, odf in outputs.items():
        if oname == detail_name:
            continue
        key, found = check_aggregates(odf, outputs.get(detail_name), inputs, detail_name.split("/")[-1] + " 시트" if detail_name else "상세 시트")
        for f in found:
            rules.append(Rule(next(rid), f"{oname} '{f['column']}' = {f['how']}", "formula", "observed",
                              ["모든 행에서 계산이 정확히 일치"]))
    return rules, notes


# ------------------------------------------------------------------ ⑤ questions

def file_questions(rules: list[Rule]) -> list[dict]:
    """Question candidates from file comparison. Ranking and the cap happen in questions.py."""
    return [{"rule": r.id, "from": "file", **r.question} for r in rules if r.question]


# ------------------------------------------------------------------ ② prompt package for the vision stage

PROMPT = """# Boswell 장면 관찰 요청

당신은 업무 녹화를 분석하는 관찰자다. 아래는 한 업무를 녹화한 영상에서 뽑은 핵심 장면들이다.

업무: {task}
목적: {goal}
결과물: {output}

## 규칙

### 장면
1. 장면마다 **본 것만** 적는다. "왜"를 추측하지 않는다.
2. 각 장면: 프로그램, 화면(메뉴/파일/시트), 이전 장면 대비 무엇이 바뀌었나.

### 단계
3. 장면들을 묶어 단계로 정리한다. 사람이 말로 설명할 수준이되, **한 단계에는 한 가지 목적만** 담는다.
   - 서로 다른 판단 기준이 적용되는 작업은 나눈다. (예: "행을 거른다"와 "값을 입력한다"는 다른 단계)
   - 머문 시간이 2분 이상인 작업은 따로 한 단계로 두고, step 끝에 걸린 시간을 적는다. 자동화 효과가 큰 곳이다.
4. 각 단계에 장면 시점을 근거로 단다.
5. source: 마커가 달린 장면이나 아래 [확인됨] 규칙에 해당하는 단계는 "confirmed", 화면에 그대로 보이면 "observed", 짐작이면 "inferred".
6. 업무와 무관해 보이는 장면은 단계에서 빼고 noise에 적는다.
   - 화면 위에 떠 있는 작은 "Boswell 마커" 창은 녹화 도구다. 업무 동작으로 보지 않는다.

### 질문
7. 답에 따라 **자동화 결과가 달라지는 것**만 묻는다. 화면이나 아래 파일 비교 결과에 이미 있는 것은 묻지 않는다.
8. 아래 항목을 하나씩 점검하고, 화면만으로 답할 수 없으면 질문으로 만든다.
   - 주기와 범위: 이 업무를 언제 하고, 어느 기간의 데이터를 다루나? 휴일이나 월말 같은 예외는?
   - 확인·비교 장면: 두 값을 나란히 보는 화면이 있다면, 서로 다를 때 어떻게 하나?
   - 결과 저장·전달: 결과를 어디에, 어떤 이름으로 두고, 누구에게 넘기나? 매번 같은가?
   - 입력 출처: 입력을 가져온 곳이 매번 같은가?
9. 답 후보는 현업 담당자가 실제로 고를 법한 **업무상의 답**으로 쓴다. 화면 동작을 설명하는 후보는 쓰지 않는다.

## 이미 파일 비교로 알아낸 것 (중복 질문 금지)
{rules}

## 장면
{scenes}

## 출력 (JSON)
{{"scenes":[{{"t":"mm:ss","app":"","screen":"","change":""}}],
 "steps":[{{"n":1,"step":"","evidence":["mm:ss"],"source":"observed"}}],
 "noise":[{{"t":"mm:ss","why":""}}],
 "questions":[{{"at":"mm:ss","text":"","options":[""],"impact":"scope"}}]}}

impact (질문의 답이 무엇에 영향을 주나, 하나만 고른다):
- "scope": 어떤 데이터를 언제, 어느 범위로 다루나 (주기, 기간, 대상)
- "data_rule": 결과 데이터의 값이나 행이 달라짐 (분류, 필터, 계산)
- "exception": 예상과 다를 때 어떻게 하나 (불일치, 오류, 누락)
- "output_delivery": 결과를 어디에 두고 누구에게 넘기나
- "input_source": 입력을 어디서 가져오나
- "other": 그 밖
"""


def main():
    fix = FIX
    cfg = yaml.safe_load((HERE / "config.yaml").read_text(encoding="utf-8"))
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "llm").mkdir(parents=True)

    markers = json.loads((fix / "markers.json").read_text(encoding="utf-8"))
    task_file = fix / "task.yaml"
    task = yaml.safe_load(task_file.read_text(encoding="utf-8")) if task_file.exists() else cfg["task"]

    sc_cfg = cfg["analysis"]["scenes"]
    scenes = pick_scenes(fix / "recording.mp4", markers, sc_cfg["change_threshold"], sc_cfg["long_dwell_seconds"])
    inputs, outputs = load_tables(fix / "input"), load_tables(fix / "output")
    rules, notes = compare_files(inputs, outputs, markers)
    candidates = file_questions(rules)

    result = {"task": task, "scenes": [asdict(s) for s in scenes], "file_notes": notes,
              "rules": [asdict(r) for r in rules], "question_candidates": candidates}
    (OUT / "analysis.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    label = {"confirmed": "확인됨", "observed": "관찰됨", "inferred": "추론됨"}
    md = [f"# 분석 결과: {task['name']}", "", f"- 목적: {task['goal']}", f"- 결과물: {task['output']}", "",
          f"## ① 핵심 장면 ({len(scenes)}개)", "", "| 시점 | 머문 시간 | 이유 | 이미지 |", "|---|---|---|---|"]
    md += [f"| {mmss(s.t)} | {mmss(s.dwell)} | {'; '.join(s.reasons)} | {s.image} |" for s in scenes]
    md += ["", "## ③ 파일 비교", ""] + [f"- {n}" for n in notes]
    md += ["", "## ④ 규칙", "", "| ID | 규칙 | 출처 | 근거 |", "|---|---|---|---|"]
    md += [f"| {r.id} | {r.text} | {label[r.source]} | {' / '.join(r.evidence)} |" for r in rules]
    md += ["", f"## ⑤ 질문 후보: 파일 비교 ({len(candidates)}개)", "",
           "순위와 상한은 화면 질문과 합친 뒤 questions.py에서 정한다.", ""]
    md += [f"- ({q['rule']}, {q['rows']}행) {q['text']}" for q in candidates]
    (OUT / "analysis.md").write_text("\n".join(md), encoding="utf-8")

    (OUT / "llm" / "prompt.md").write_text(PROMPT.format(
        task=task["name"], goal=task["goal"], output=task["output"],
        rules="\n".join(f"- {r.id} [{label[r.source]}] {r.text}" for r in rules),
        scenes="\n".join(f"- {mmss(s.t)} (머문 시간 {mmss(s.dwell)}) {s.image}"
                         + (f" — 마커: {', '.join(x[8:] for x in s.reasons if x.startswith('marker'))}" if any(x.startswith('marker') for x in s.reasons) else "")
                         for s in scenes)), encoding="utf-8")

    print(f"scenes {len(scenes)} | rules {len(rules)} | question candidates {len(candidates)}")
    print(f"report: {OUT / 'analysis.md'}")


if __name__ == "__main__":
    main()
