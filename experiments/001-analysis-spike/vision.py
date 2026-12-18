"""Run the vision stage on a real model: out/llm/prompt.md + out/keyframes -> out/llm/response.json

Reads BOSWELL_LLM_BASE_URL, BOSWELL_LLM_API_KEY, BOSWELL_LLM_MODEL from the repo root .env
(any OpenAI-compatible endpoint whose model accepts images).

Usage:
  python analyze.py      # first, to build out/
  python vision.py       # add --check to only test the connection
"""

from __future__ import annotations

import base64
import json
import os
import re
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from verify import summary, verify

HERE = Path(__file__).resolve().parent
from paths import FIX, OUT  # noqa: E402
load_dotenv(HERE.parents[1] / ".env")


def client_and_model() -> tuple[OpenAI, str]:
    base, key, model = (os.getenv(k, "").strip() for k in
                        ("BOSWELL_LLM_BASE_URL", "BOSWELL_LLM_API_KEY", "BOSWELL_LLM_MODEL"))
    missing = [n for n, v in [("BOSWELL_LLM_BASE_URL", base), ("BOSWELL_LLM_MODEL", model)] if not v]
    if missing:
        sys.exit(f"Set {', '.join(missing)} in .env at the repo root (see .env.example).")
    return OpenAI(base_url=base, api_key=key or "none", timeout=600), model


def image_part(path: Path) -> dict:
    data = base64.b64encode(path.read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}}


def parse_json(text: str):
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def main():
    client, model = client_and_model()

    if "--check" in sys.argv:
        t = time.time()
        r = client.chat.completions.create(model=model, max_tokens=20,
                                           messages=[{"role": "user", "content": "Reply with: ok"}])
        print(f"connected: {model} answered {r.choices[0].message.content!r} in {time.time() - t:.1f}s")
        return

    prompt = (OUT / "llm" / "prompt.md").read_text(encoding="utf-8")
    images = sorted((OUT / "keyframes").glob("*.png"))
    if not images:
        sys.exit("Run analyze.py first.")
    content = [{"type": "text", "text": prompt}]
    for img in images:
        content += [{"type": "text", "text": f"[{img.name}]"}, image_part(img)]

    t = time.time()
    r = client.chat.completions.create(model=model, temperature=0,
                                       messages=[{"role": "user", "content": content}])
    secs = time.time() - t
    text = r.choices[0].message.content or ""
    usage = r.usage.model_dump() if r.usage else {}

    parsed = parse_json(text)
    scenes = json.loads((OUT / "analysis.json").read_text(encoding="utf-8"))["scenes"]
    checked = verify(parsed, scenes)
    result = {"model": model, "seconds": round(secs, 1), "images": len(images), "usage": usage,
              "verified": checked, "parsed": parsed, "raw": text}
    (OUT / "llm" / "response.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    sys.stdout.reconfigure(encoding="utf-8")
    print(f"{model}: {secs:.1f}s, {len(images)} images, tokens {usage.get('prompt_tokens')} in / {usage.get('completion_tokens')} out")
    print(summary(checked) if parsed else "could not parse JSON, see raw")
    print(f"saved: {OUT / 'llm' / 'response.json'}")


if __name__ == "__main__":
    main()
