"""Check a vision-model response against what we actually know about the recording.

The model may cite scenes that don't exist, or state durations it made up.
Anything that doesn't check out is dropped, with the reason kept.

Checks:
  - every timestamp (scene, step evidence, noise, question) must be a real key scene
  - durations written in text ("5분 19초", "13:58") must match the scene's real stay time
  - a scene can't be both noise and evidence for a step

Usage:
  python verify.py [response.json]     # default: out/llm/response.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
from paths import FIX, OUT  # noqa: E402
TOLERANCE = 2  # seconds


def to_sec(ts: str) -> int | None:
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(ts))
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


DURATION = re.compile(r"(\d+)\s*분\s*(\d+)\s*초|(\d+)\s*분(?!\s*\d)|(\d+)\s*초|\((\d{1,2}):(\d{2})\)")


def durations_in(text: str) -> list[tuple[str, int]]:
    """Durations written in text, in seconds."""
    found = []
    for m in DURATION.finditer(str(text)):
        if m.group(1):
            secs = int(m.group(1)) * 60 + int(m.group(2))
        elif m.group(3):
            secs = int(m.group(3)) * 60
        elif m.group(4):
            secs = int(m.group(4))
        else:
            secs = int(m.group(5)) * 60 + int(m.group(6))
        found.append((m.group(0), secs))
    return found


class Checker:
    def __init__(self, scenes: list[dict]):
        self.scenes = sorted(scenes, key=lambda s: s["t"])
        self.rejected: list[dict] = []
        self.warnings: list[dict] = []

    def scene_at(self, ts) -> dict | None:
        sec = to_sec(ts)
        if sec is None:
            return None
        return next((s for s in self.scenes if abs(int(s["t"]) - sec) <= 1), None)

    def span(self, found: list[dict]) -> int:
        """Seconds from the first cited scene to the end of the last one."""
        first, last = min(found, key=lambda s: s["t"]), max(found, key=lambda s: s["t"])
        return int(last["t"] + last["dwell"] - first["t"])

    def durations_ok(self, text: str, cited: list[dict]) -> list[str]:
        """Return the durations in text that match no real stay time."""
        if not cited:
            return [d for d, _ in durations_in(text)]
        # any run of back-to-back cited scenes: a step often spans a screen split by a marker
        order = sorted(cited, key=lambda s: s["t"])
        real = {self.span(order[i:j]) for i in range(len(order)) for j in range(i + 1, len(order) + 1)}
        real |= {int(sum(s["dwell"] for s in order[i:j])) for i in range(len(order)) for j in range(i + 1, len(order) + 1)}
        return [d for d, secs in durations_in(text) if not any(abs(secs - r) <= TOLERANCE for r in real)]

    def reject(self, section: str, item: dict, why: str):
        self.rejected.append({"section": section, "item": item, "why": why})

    def run(self, parsed: dict) -> dict:
        out = {}

        out["scenes"] = []
        for sc in parsed.get("scenes", []):
            if self.scene_at(sc.get("t")):
                out["scenes"].append(sc)
            else:
                self.reject("scenes", sc, f"{sc.get('t')}에 해당하는 장면이 없음")

        step_scenes: set[float] = set()
        out["steps"] = []
        for st in parsed.get("steps", []):
            ev = st.get("evidence", [])
            cited = [s for s in (self.scene_at(t) for t in ev) if s]
            bad_ts = [t for t in ev if not self.scene_at(t)]
            if not cited:
                self.reject("steps", st, "근거 시점이 모두 없는 장면")
                continue
            if bad_ts:
                st = {**st, "evidence": [t for t in ev if self.scene_at(t)]}
                self.warnings.append({"section": "steps", "n": st.get("n"), "why": f"없는 근거 시점 제거: {bad_ts}"})
            if wrong := self.durations_ok(st.get("step", ""), cited):
                # the step can still be right; only the time claim is dropped
                st = {**st, "duration_unverified": wrong}
                self.warnings.append({"section": "steps", "n": st.get("n"), "why": f"시간이 실제와 다름, 시간 주장만 버림: {wrong} (실제 머문 시간 "
                                      f"{', '.join(f'{int(s['dwell']) // 60}분 {int(s['dwell']) % 60}초' for s in cited)})"})
            step_scenes |= {s["t"] for s in cited}
            out["steps"].append(st)

        out["noise"] = []
        for nz in parsed.get("noise", []):
            sc = self.scene_at(nz.get("t"))
            if not sc:
                self.reject("noise", nz, f"{nz.get('t')}에 해당하는 장면이 없음")
                continue
            why = []
            if sc["t"] in step_scenes:
                why.append(f"{nz.get('t')} 장면은 단계의 근거로도 쓰였음 (모순)")
            if wrong := self.durations_ok(nz.get("why", ""), [sc]):
                why.append(f"시간이 실제와 다름: {wrong} (실제 머문 시간 {int(sc['dwell'])}초)")
            if why:
                self.reject("noise", nz, "; ".join(why))
            else:
                out["noise"].append(nz)

        out["questions"] = []
        for q in parsed.get("questions", []):
            if self.scene_at(q.get("at")):
                out["questions"].append(q)
            else:
                self.reject("questions", q, f"{q.get('at')}에 해당하는 장면이 없음")
        return out


def verify(parsed: dict, scenes: list[dict]) -> dict:
    c = Checker(scenes)
    kept = c.run(parsed or {})
    return {"kept": kept, "rejected": c.rejected, "warnings": c.warnings}


def summary(v: dict) -> str:
    k = v["kept"]
    lines = [f"verified: scenes {len(k['scenes'])} | steps {len(k['steps'])} | noise {len(k['noise'])} | "
             f"questions {len(k['questions'])} | rejected {len(v['rejected'])} | warnings {len(v['warnings'])}"]
    for r in v["rejected"]:
        lines.append(f"  ✗ [{r['section']}] {r['why']}")
    for w in v["warnings"]:
        lines.append(f"  ! [{w['section']}] {w['why']}")
    return "\n".join(lines)


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / "llm" / "response.json"
    resp = json.loads(path.read_text(encoding="utf-8"))
    scenes = json.loads((OUT / "analysis.json").read_text(encoding="utf-8"))["scenes"]
    v = verify(resp.get("parsed"), scenes)
    resp["verified"] = v
    path.write_text(json.dumps(resp, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(summary(v))


if __name__ == "__main__":
    main()
