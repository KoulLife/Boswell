"""A task for a person to record by hand: a household budget with daily totals.

Writes only the input file, task.yaml, an empty markers.json, and a guide into ./fixture_budget.
The person records the screen and saves the output file. Never overwrites a recording or output.
All data is made up.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.styles import Font

HERE = Path(__file__).resolve().parent
FIX = HERE / "fixture_budget"

PLACES = {
    "식비": ["편의점 역삼점", "김밥천국 강남점", "동네식당", "카페 모카", "빵집 아침", "마트 장보기"],
    "교통": ["지하철", "버스", "택시"],
    "생활": ["다이소", "약국", "세탁소"],
}
AMOUNT = {"식비": (3_000, 25_000, 500), "교통": (1_250, 1_600, 50), "생활": (2_000, 30_000, 1_000)}
TAXI = (8_000, 18_000, 100)

GUIDE = """# 가계부 정리 녹화 안내

## 녹화 전
- 이 폴더의 `input/카드내역.xlsx`를 엑셀로 열어 두세요. (가짜 데이터)
- Windows 캡처 도구(Win+Shift+S → 녹화) 또는 OBS로 화면 전체를 녹화합니다.

## 녹화하면서 할 일 (5분 안팎, 평소 하던 대로 해도 됩니다)
1. 상태가 "취소"인 건은 뺍니다.
2. 새 파일 `가계부.xlsx`의 "내역" 시트에 날짜, 사용처, 금액을 옮깁니다.
3. "분류" 열을 만들고 식비 / 교통 / 생활 중 하나를 입력합니다.
4. "일별" 시트에 날짜별 금액 합계를 만듭니다. (열: 날짜, 합계)
5. 중간에 업무와 상관없는 창(웹 검색 등)을 10초쯤 열었다 닫습니다.
6. 저장합니다.

## 녹화 후
1. 녹화 파일을 이 폴더에 `recording.mp4`로 둡니다.
2. 만든 `가계부.xlsx`를 `output/`에 둡니다.
3. 취소 건을 뺀 순간이 영상 몇 초인지 확인해서 `markers.json`에 적습니다.
   예: 1분 15초면 `[{"t": 75, "type": "rule", "text": "취소 건은 뺌"}]`
4. 실행 (PowerShell, experiments\\001-analysis-spike 에서):
   ```
   $env:FIXTURE = "fixture_budget"
   python analyze.py
   python vision.py
   python questions.py
   ```
5. 결과: `out\\fixture_budget\\analysis.md`, `out\\fixture_budget\\questions.md`
"""


def main():
    rng = random.Random(1218)
    rows = []
    for day in range(1, 11):
        for _ in range(rng.choice([2, 3, 3, 4])):
            cat = rng.choices(list(PLACES), weights=[6, 3, 1])[0]
            place = rng.choice(PLACES[cat])
            lo, hi, step = TAXI if place == "택시" else AMOUNT[cat]
            rows.append([f"2026-12-{day:02d}", place, rng.randrange(lo, hi, step), "승인"])
    for i in rng.sample(range(len(rows)), 4):
        rows[i][3] = "취소"

    (FIX / "input").mkdir(parents=True, exist_ok=True)
    (FIX / "output").mkdir(exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "카드내역"
    ws.append(["날짜", "사용처", "금액", "상태"])
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in rows:
        ws.append(r)
    for col, w in zip("ABCD", (12, 18, 10, 8)):
        ws.column_dimensions[col].width = w
    for cell in ws["C"][1:]:
        cell.number_format = "#,##0"
    wb.save(FIX / "input" / "카드내역.xlsx")

    (FIX / "task.yaml").write_text(yaml.safe_dump({
        "name": "가계부 정리 - 일별 지출 합계", "goal": "카드 사용 내역을 분류하고 날짜별 지출 합계를 낸다",
        "output": "가계부 엑셀 (내역, 일별)"}, allow_unicode=True), encoding="utf-8")
    if not (FIX / "markers.json").exists():
        (FIX / "markers.json").write_text("[]\n", encoding="utf-8")
    (FIX / "안내.md").write_text(GUIDE, encoding="utf-8")
    kept = [r for r in rows if r[3] == "승인"]
    print(f"{FIX}: {len(rows)} rows ({len(rows) - len(kept)} cancelled), {len({r[0] for r in kept})} days")


if __name__ == "__main__":
    main()
