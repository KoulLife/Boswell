"""Second fake task, different in kind from the daily cash report: monthly corporate-card expense settlement.

What's different on purpose:
  - rows are dropped by what a free-text memo *contains*, not by a status value
  - a second input file (account code table) is joined in
  - amounts are transformed (a meal cap), not just copied
  - the summary has 6 rows (one per employee), not 2
  - a step that only exists on screen: submitting for approval in a groupware

Everything is made up. Output goes to ./fixture_expense (run with FIXTURE=fixture_expense).
"""

from __future__ import annotations

import json
import random
import shutil
from datetime import date, timedelta

import yaml

import make_fixture as mf

FIX = mf.HERE / "fixture_expense"
mf.FIX, mf.SCREENS = FIX, FIX / "screens"

EMPLOYEES = [("E101", "김민준", "영업팀"), ("E102", "이서연", "영업팀"), ("E103", "박도윤", "개발팀"),
             ("E104", "최하은", "개발팀"), ("E105", "정시우", "경영지원팀"), ("E106", "강지아", "경영지원팀")]
SHOPS = {"식대": ["한솥도시락", "김밥나라", "본가죽", "가상한우", "스시하루"], "택시": ["가상택시"],
         "주유": ["가상주유소"], "문구": ["모닝문구"], "서적": ["가상문고"]}
ACCOUNTS = [("식대", "복리후생비"), ("택시", "여비교통비"), ("주유", "차량유지비"), ("문구", "소모품비"),
            ("서적", "도서인쇄비"), ("숙박", "여비교통비")]
MEAL_CAP = 30_000


def make_rows(rng: random.Random) -> list[dict]:
    rows = []
    kinds = ["식대"] * 22 + ["택시"] * 7 + ["주유"] * 4 + ["문구"] * 4 + ["서적"] * 3
    rng.shuffle(kinds)
    for i, kind in enumerate(kinds):
        emp = EMPLOYEES[i % len(EMPLOYEES)]
        amount = {"식대": rng.randrange(8_000, 90_000, 500), "택시": rng.randrange(6_000, 40_000, 100),
                  "주유": rng.randrange(40_000, 90_000, 1_000), "문구": rng.randrange(3_000, 30_000, 500),
                  "서적": rng.randrange(12_000, 45_000, 500)}[kind]
        memo = rng.choice(["", "", "", "거래처 미팅", "야근", "팀 회의"]) if kind == "식대" else ""
        rows.append({"사용일": date(2026, 12, 1) + timedelta(days=rng.randrange(0, 28)), "사원번호": emp[0],
                     "사원명": emp[1], "부서": emp[2], "가맹점": rng.choice(SHOPS[kind]), "업종": kind,
                     "금액": amount, "메모": memo})
    for idx, memo in zip(rng.sample(range(len(rows)), 3), ["개인 사용", "개인용 - 급여 차감", "개인"]):
        rows[idx]["메모"] = memo
    rows.sort(key=lambda r: (r["사용일"], r["사원번호"]))
    return rows


def settle(r: dict) -> int:
    return min(r["금액"], MEAL_CAP) if r["업종"] == "식대" else r["금액"]


def build_files(rows: list[dict]) -> dict:
    cols = ["사용일", "사원번호", "사원명", "부서", "가맹점", "업종", "금액", "메모"]
    mf.write_xlsx(FIX / "input/card_202612.xlsx",
                  {"이용내역": [cols] + [[r[c].isoformat() if c == "사용일" else r[c] for c in cols] for r in rows]})
    mf.write_xlsx(FIX / "input/account_codes.xlsx", {"계정과목표": [["업종", "계정과목"]] + [list(a) for a in ACCOUNTS]})

    acct = dict(ACCOUNTS)
    kept = sorted([r for r in rows if "개인" not in r["메모"]], key=lambda r: (r["사원번호"], r["사용일"]))
    detail = [["사용일", "사원명", "부서", "가맹점", "계정과목", "승인금액", "정산금액"]] + [
        [r["사용일"].isoformat(), r["사원명"], r["부서"], r["가맹점"], acct[r["업종"]], r["금액"], settle(r)] for r in kept]
    per = [["사원명", "부서", "건수", "승인금액", "정산금액"]]
    for _, name, dept in EMPLOYEES:
        mine = [r for r in kept if r["사원명"] == name]
        per.append([name, dept, len(mine), sum(r["금액"] for r in mine), sum(settle(r) for r in mine)])
    mf.write_xlsx(FIX / "output/expense_202612.xlsx", {"내역": detail, "사원별": per})
    return {"kept": kept, "detail": detail, "per": per}


def portal(menu: str, content: str, path: str) -> str:
    return mf.bank_frame(menu, content, path).replace("gasang-bank", "gasang-card").replace("가상은행 기업뱅킹", "가상카드 법인카드").replace(
        ">이체<", ">이용내역<").replace(">대출<", ">청구서<").replace(">외환<", ">한도<").replace(">공과금<", ">포인트<")


def build_screens(rows: list[dict], built: dict) -> list[tuple[str, int]]:
    cols = ["사용일", "사원번호", "사원명", "부서", "가맹점", "업종", "금액", "메모"]
    raw = [[r["사용일"].isoformat(), r["사원번호"], r["사원명"], r["부서"], r["가맹점"], r["업종"], r["금액"], r["메모"]] for r in rows]
    kept = [row for row in raw if "개인" not in row[7]]
    acct = dict(ACCOUNTS)
    with_acct = [row + [acct[row[5]]] for row in kept]
    with_settle = [row + [min(row[6], MEAL_CAP) if row[5] == "식대" else row[6]] for row in with_acct]
    table = ("<table><tr><th>사용일</th><th>사원명</th><th>가맹점</th><th>업종</th><th>금액</th><th>메모</th></tr>"
             + "".join(f"<tr><td>{r['사용일']}</td><td>{r['사원명']}</td><td>{r['가맹점']}</td><td>{r['업종']}</td>"
                       f"<td class='r'>{r['금액']:,}</td><td>{r['메모']}</td></tr>" for r in rows[:22]) + "</table>")
    s = []
    s.append((portal("", "<h2>법인카드 메인</h2><p>(주)가상물산 법인카드 6매 사용 중</p>", "/main"), 30))
    s.append((portal("이용내역", "<h2>이용내역 조회</h2><div class='form'>카드 <input value='전체 카드'> 기간 "
                     "<input value='2026-12-01'> ~ <input value='2026-12-31'> <span class='btn'>조회</span></div>", "/usage"), 40))
    s.append((mf.page("<div class='bar'><div class='url'>https://mail.gasang.example/inbox</div></div>"
                      "<div class='bank'><header>가상메일</header><main><h2>받은편지함</h2><table>"
                      "<tr><td>[공지] 연말 사무실 대청소 안내</td></tr><tr><td>RE: 1월 워크숍 장소</td></tr></table></main></div>"), 20))
    s.append((portal("이용내역", "<h2>이용내역 조회</h2><div class='form'>기간 <input value='2026-12-01'> ~ "
                     "<input value='2026-12-31'> <span class='btn'>조회</span> <span class='btn gray'>엑셀 다운로드</span></div>"
                     + table + f"<p style='margin-top:8px;color:#666'>총 {len(rows)}건</p>", "/usage?m=202612"), 30))
    s.append((portal("이용내역", "<h2>이용내역 조회</h2>" + table + "<div class='modal'><b>다운로드 완료</b><br><br>"
                     f"card_202612.xlsx ({len(rows)}건)<br><br><span class='btn'>확인</span></div>", "/usage?m=202612"), 15))
    s.append((mf.excel_frame("card_202612.xlsx", ["이용내역"], "이용내역", cols, raw), 30))
    dd = ("<div class='dd' style='left:900px;top:52px;width:260px'><b>텍스트 필터: 메모</b><hr style='margin:6px 0'>"
          "다음을 포함하지 않음:<br><input value='개인' style='width:100%;margin:6px 0'><br>"
          "<span class='btn' style='background:#217346'>확인</span></div>")
    s.append((mf.excel_frame("card_202612.xlsx", ["이용내역"], "이용내역", cols, raw, "H1", "메모", dd), 60))
    s.append((mf.excel_frame("card_202612.xlsx", ["이용내역"], "이용내역", cols, kept, "H1", "메모",
                             f"<p style='position:absolute;right:20px;bottom:8px;color:#555'>{len(raw)}개 중 {len(kept)}개의 레코드가 있습니다.</p>"), 30))
    s.append((mf.excel_frame("card_202612.xlsx", ["이용내역"], "이용내역", cols + ["계정과목"], with_acct, "I2",
                             "=VLOOKUP(F2,[account_codes.xlsx]계정과목표!$A:$B,2,FALSE)", highlight_col=8), 90))
    s.append((mf.excel_frame("card_202612.xlsx", ["이용내역"], "이용내역", cols + ["계정과목", "정산금액"], with_settle, "J2",
                             f'=IF(F2="식대",MIN(G2,{MEAL_CAP}),G2)', highlight_col=9), 120))
    s.append((mf.excel_frame("expense_202612.xlsx", ["내역", "사원별"], "내역", built["detail"][0], built["detail"][1:], "A2"), 60))
    s.append((mf.excel_frame("expense_202612.xlsx", ["내역", "사원별"], "사원별", built["per"][0], built["per"][1:], "E2",
                             "=SUMIFS(내역!G:G,내역!B:B,A2)", highlight_col=4), 45))
    total = sum(p[4] for p in built["per"][1:])
    s.append((mf.page("<div class='bar'><div class='url'>https://gw.gasang.example/approval/new?form=expense</div></div>"
                      "<div class='bank'><header>가상그룹웨어 · 전자결재</header><main><h2>기안: 경비정산서 (2026년 12월 법인카드)</h2>"
                      "<table><tr><th>결재선</th><td>기안 정시우 → 경영지원팀장 → 재무이사</td></tr>"
                      f"<tr><th>정산 총액</th><td class='r'>{total:,}원</td></tr>"
                      "<tr><th>첨부</th><td>expense_202612.xlsx, card_202612.xlsx</td></tr>"
                      "<tr><th>본문</th><td>12월 법인카드 사용분 정산 건입니다. 개인 사용분은 제외하였습니다.</td></tr></table>"
                      "<br><span class='btn'>상신</span></main></div>"), 90))
    s.append((mf.page("<div class='bar'><div class='url'>https://gw.gasang.example/approval/sent</div></div>"
                      "<div class='bank'><header>가상그룹웨어 · 전자결재</header><main><h2>상신함</h2>"
                      "<table><tr><th>문서</th><th>상태</th></tr><tr><td>경비정산서 (2026년 12월 법인카드)</td><td>결재 대기 (경영지원팀장)</td></tr></table>"
                      "</main></div>"), 20))
    return s


def main():
    if FIX.exists():
        shutil.rmtree(FIX)
    rng = random.Random(2612)
    rows = make_rows(rng)
    built = build_files(rows)
    screens = build_screens(rows, built)
    total = mf.make_video(mf.render(screens))
    starts, t = [], 0
    for _, secs in screens:
        starts.append(t)
        t += secs
    markers = [{"t": starts[9] + 5, "type": "rule", "text": "식대는 1인 1회 3만원까지만 인정"}]
    (FIX / "markers.json").write_text(json.dumps(markers, ensure_ascii=False, indent=2), encoding="utf-8")
    (FIX / "task.yaml").write_text(yaml.safe_dump({
        "name": "경비 정산 - 법인카드 월 정산", "goal": "법인카드 사용분을 사원별로 정산해 결재를 올린다",
        "output": "경비정산 엑셀 (내역, 사원별) + 전자결재 상신"}, allow_unicode=True), encoding="utf-8")
    truth = {
        "screen_starts_sec": starts,
        "noise": ["00:70 메일 받은편지함 (업무 아님)"],
        "rules": [
            "E1 메모에 '개인'이 들어간 건은 제외 (3건) — 마커 없음, 화면 03:00 텍스트 필터에서만 보임",
            "E2 업종 → 계정과목: 계정과목표(account_codes.xlsx)와 연결",
            "E3 정산금액: 식대는 1인 1회 30,000원 한도, 나머지는 승인금액 그대로 — 마커 있음",
            "E4 사원별: 건수, 승인금액 합계, 정산금액 합계",
            "E5 전자결재로 상신 (결재선: 기안 → 경영지원팀장 → 재무이사), 첨부 2개 — 화면에서만",
        ],
    }
    (FIX / "ground_truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"fixture ready: {len(rows)} card rows, {len(built['kept'])} kept, video {total // 60}:{total % 60:02d}")


if __name__ == "__main__":
    main()
