"""Generate a fake "daily cash report" task: input/output files, a screen recording, and markers.

Everything here is made up: the bank, the companies, the people, the amounts.

Output (in ./fixture):
  input/bank_20261217.xlsx      bank transactions downloaded from a fake bank
  input/report_20261216.xlsx    yesterday's daily cash report (opening balances)
  output/report_20261217.xlsx   today's report, built by the "business user"
  recording.mp4                 a fake screen recording of the work
  markers.json                  text markers left during the recording
  ground_truth.json             the rules used to build the output (answer key, never read by analyze.py)
"""

from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import Workbook

HERE = Path(__file__).resolve().parent
FIX = HERE / "fixture"
SCREENS = FIX / "screens"

ACCOUNTS = {"100-200-300001": "운영", "100-200-300002": "급여"}
OPENING = {"100-200-300001": 152_300_000, "100-200-300002": 48_000_000}
CUSTOMERS = ["한빛상사", "다온테크", "미래물산"]
VENDORS = ["서진물류", "그린오피스", "대명전자"]
PEOPLE = ["김민준", "이서연", "박도윤", "최하은", "정시우", "강지아", "조예준", "윤수아", "장이안", "임하린", "한도현", "오지유"]

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/google-chrome",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


# ---------------------------------------------------------------- data

def make_transactions(rng: random.Random) -> list[dict]:
    rows: list[dict] = []

    def add(memo, acct, dep=0, wd=0):
        rows.append({"적요": memo, "계좌번호": acct, "입금액": dep, "출금액": wd})

    ops, pay = "100-200-300001", "100-200-300002"
    for p in PEOPLE:  # 12 payroll
        add(f"12월 급여 {p}", pay, wd=rng.randrange(2_800_000, 5_200_000, 10_000))
    for i in range(10):  # 10 vendor payments
        add(VENDORS[i % 3], ops, wd=rng.randrange(400_000, 9_000_000, 10_000))
    for i in range(14):  # 14 customer receipts
        add(CUSTOMERS[i % 3], ops, dep=rng.randrange(1_000_000, 25_000_000, 10_000))
    for memo in ["입금 3812", "홍길동", "입금", "이OO", "ATM입금", "무통장 7731"]:  # 6 unknown deposits
        add(memo, ops, dep=rng.randrange(50_000, 3_000_000, 10_000))
    for i in range(4):  # 4 card payments
        add("가상카드 결제", ops, wd=rng.randrange(300_000, 2_000_000, 10_000))
    for i in range(4):  # 4 transfer fees
        add("이체수수료", ops if i % 2 else pay, wd=500)

    rng.shuffle(rows)
    start = datetime(2026, 12, 17, 9, 0)
    for i, r in enumerate(rows):
        r["거래일시"] = start + timedelta(minutes=10 * i + rng.randrange(0, 9))
        r["상태"] = "완료"
    # 6 pending + 2 cancelled
    for i, idx in enumerate(rng.sample(range(len(rows)), 8)):
        rows[idx]["상태"] = "신청중" if i < 6 else "취소"
    rows.sort(key=lambda r: r["거래일시"])
    return rows


def classify(r: dict) -> str:
    memo = r["적요"]
    if "급여" in memo:
        return "급여"
    if "수수료" in memo:
        return "수수료"
    if "카드" in memo:
        return "카드 결제"
    if memo in VENDORS:
        return "거래처 지급"
    if memo in CUSTOMERS:
        return "매출 입금"
    return "가수금"


def write_xlsx(path: Path, sheets: dict[str, list[list]]):
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for row in rows:
            ws.append(row)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def build_files(tx: list[dict]) -> dict:
    cols = ["거래일시", "계좌번호", "적요", "입금액", "출금액", "상태"]
    write_xlsx(FIX / "input/bank_20261217.xlsx",
               {"거래내역": [cols] + [[r[c] for c in cols] for r in tx]})

    write_xlsx(FIX / "input/report_20261216.xlsx", {
        "잔액": [["계좌", "용도", "전일잔액", "입금", "출금", "당일잔액"]]
        + [[a, ACCOUNTS[a], OPENING[a] - 5_000_000, 9_000_000, 4_000_000, OPENING[a]] for a in ACCOUNTS],
    })

    kept = [r for r in tx if r["상태"] == "완료"]
    kept.sort(key=lambda r: (r["계좌번호"], r["거래일시"]))
    detail = [["일자", "계좌", "구분", "적요", "입금", "출금"]] + [
        [r["거래일시"].strftime("%Y-%m-%d"), r["계좌번호"], classify(r), r["적요"], r["입금액"], r["출금액"]]
        for r in kept
    ]
    summary = [["계좌", "용도", "전일잔액", "입금", "출금", "당일잔액"]]
    closing = {}
    for a in ACCOUNTS:
        dep = sum(r["입금액"] for r in kept if r["계좌번호"] == a)
        wd = sum(r["출금액"] for r in kept if r["계좌번호"] == a)
        closing[a] = OPENING[a] + dep - wd
        summary.append([a, ACCOUNTS[a], OPENING[a], dep, wd, closing[a]])
    write_xlsx(FIX / "output/report_20261217.xlsx", {"입출금": detail, "잔액": summary})
    return {"kept": kept, "closing": closing, "detail": detail, "summary": summary}


# ---------------------------------------------------------------- screens

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:1280px;height:800px;font-family:'Malgun Gothic','Apple SD Gothic Neo',sans-serif;background:#f0f0f0;font-size:13px;color:#222;overflow:hidden}
.bar{height:34px;background:#dee1e6;display:flex;align-items:center;padding:0 12px;gap:10px}
.url{flex:1;background:#fff;border-radius:14px;padding:5px 14px;color:#444}
.bank{background:#fff;height:766px}
.bank header{background:#0b3d6e;color:#fff;padding:14px 28px;font-size:18px;font-weight:bold;display:flex;gap:28px;align-items:center}
.bank header span{font-size:13px;font-weight:normal;opacity:.85}
.bank header span.on{opacity:1;border-bottom:2px solid #fff;padding-bottom:2px}
.bank main{padding:22px 28px}
.bank h2{font-size:17px;margin-bottom:14px;color:#0b3d6e}
.form{display:flex;gap:12px;align-items:center;background:#f5f8fb;border:1px solid #d6e0ea;padding:12px;margin-bottom:14px}
.form input{border:1px solid #aaa;padding:4px 8px;width:130px}
.btn{background:#0b3d6e;color:#fff;padding:6px 16px;border-radius:3px}
.btn.gray{background:#888}
table{border-collapse:collapse;width:100%}
.bank th{background:#e9eef4;border:1px solid #cfd8e3;padding:5px;font-weight:bold}
.bank td{border:1px solid #e1e6ec;padding:4px 6px}
.r{text-align:right}
.modal{position:absolute;left:440px;top:300px;width:400px;background:#fff;border:1px solid #888;box-shadow:0 6px 30px rgba(0,0,0,.35);padding:22px}
.xl .title{height:30px;background:#217346;color:#fff;display:flex;align-items:center;padding:0 12px}
.xl .ribbon{height:56px;background:#f3f3f3;border-bottom:1px solid #d0d0d0;display:flex;gap:22px;align-items:center;padding:0 14px;color:#555}
.xl .fx{height:26px;background:#fff;border-bottom:1px solid #d0d0d0;display:flex;align-items:center;padding:0 8px;gap:10px}
.xl .grid{background:#fff;height:620px;overflow:hidden;position:relative}
.xl th{background:#f0f0f0;border:1px solid #d4d4d4;font-weight:normal;color:#555;padding:2px 4px}
.xl td{border:1px solid #e2e2e2;padding:2px 6px;height:22px;white-space:nowrap}
.xl td.h{font-weight:bold;background:#fafafa}
.xl td.rn{background:#f0f0f0;color:#555;text-align:center;width:36px}
.xl .tabs{height:28px;background:#f3f3f3;border-top:1px solid #ccc;display:flex;gap:2px;padding-left:40px}
.xl .tabs span{padding:5px 16px;color:#555}
.xl .tabs span.on{background:#fff;color:#217346;font-weight:bold;border-bottom:2px solid #217346}
.hl{background:#fff2b3 !important}
.dd{position:absolute;background:#fff;border:1px solid #999;box-shadow:0 4px 14px rgba(0,0,0,.25);padding:10px;width:200px}
.split{display:flex;height:766px}
.split>div{flex:1;border-right:3px solid #999}
"""


def page(body: str) -> str:
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"


def bank_frame(menu: str, content: str, url_path: str) -> str:
    menus = ["조회", "이체", "대출", "외환", "공과금"]
    nav = "".join(f"<span class='{'on' if m == menu else ''}'>{m}</span>" for m in menus)
    return page(
        f"<div class='bar'>◀ ▶ ⟳<div class='url'>https://corp.gasang-bank.example{url_path}</div></div>"
        f"<div class='bank'><header>가상은행 기업뱅킹 {nav}</header><main>{content}</main></div>"
    )


def won(n: int) -> str:
    return f"{n:,}" if n else ""


def bank_table(tx: list[dict], limit: int = 24) -> str:
    head = "<tr><th>거래일시</th><th>계좌번호</th><th>적요</th><th>입금액</th><th>출금액</th><th>상태</th></tr>"
    body = "".join(
        f"<tr><td>{r['거래일시']:%Y-%m-%d %H:%M}</td><td>{r['계좌번호']}</td><td>{r['적요']}</td>"
        f"<td class='r'>{won(r['입금액'])}</td><td class='r'>{won(r['출금액'])}</td><td>{r['상태']}</td></tr>"
        for r in tx[:limit]
    )
    return f"<table>{head}{body}</table><p style='margin-top:8px;color:#666'>총 {len(tx)}건 중 1–{min(limit, len(tx))}</p>"


def excel_frame(filename: str, sheets: list[str], active: str, header: list[str], rows: list[list],
                cell: str = "A1", formula: str = "", extra: str = "", highlight_col: int | None = None) -> str:
    letters = "ABCDEFGHIJ"[: len(header)]
    th = "<tr><th></th>" + "".join(f"<th>{c}</th>" for c in letters) + "</tr>"
    h = "<tr><td class='rn'>1</td>" + "".join(f"<td class='h'>{c}</td>" for c in header) + "</tr>"
    body = ""
    for i, row in enumerate(rows[:24], start=2):
        tds = ""
        for j, v in enumerate(row):
            cls = "r" if isinstance(v, int) else ""
            if highlight_col is not None and j == highlight_col:
                cls += " hl"
            tds += f"<td class='{cls}'>{won(v) if isinstance(v, int) else v}</td>"
        body += f"<tr><td class='rn'>{i}</td>{tds}</tr>"
    tabs = "".join(f"<span class='{'on' if s == active else ''}'>{s}</span>" for s in sheets)
    return page(
        f"<div class='xl'><div class='title'>{filename} - Excel</div>"
        f"<div class='ribbon'><b style='color:#217346'>홈</b><span>삽입</span><span>페이지 레이아웃</span><span>수식</span><span>데이터</span><span>검토</span><span>보기</span></div>"
        f"<div class='fx'><b>{cell}</b> <i>fx</i> {formula}</div>"
        f"<div class='grid'><table>{th}{h}{body}</table>{extra}</div><div class='tabs'>{tabs}</div></div>"
    )


def build_screens(tx: list[dict], built: dict) -> list[tuple[str, int]]:
    """Return [(html, seconds)] in recording order."""
    kept = [r for r in tx if r["상태"] == "완료"]
    bank_rows = [[f"{r['거래일시']:%Y-%m-%d %H:%M}", r["계좌번호"], r["적요"], r["입금액"], r["출금액"], r["상태"]] for r in tx]
    kept_rows = [row for row in bank_rows if row[5] == "완료"]
    cols = ["거래일시", "계좌번호", "적요", "입금액", "출금액", "상태"]
    detail_h, detail = built["detail"][0], built["detail"][1:]
    summary_h, summary = built["summary"][0], built["summary"][1:]
    half = [row + ([classify(r)] if i < 11 else [""]) for i, (row, r) in enumerate(zip(kept_rows, kept))]
    full = [row + [classify(r)] for row, r in zip(kept_rows, kept)]

    s = []
    s.append((bank_frame("", "<h2>기업뱅킹 메인</h2><p>(주)가상물산 님, 환영합니다.</p><br>"
                         "<table><tr><th>계좌번호</th><th>용도</th></tr>"
                         + "".join(f"<tr><td>{a}</td><td>{u}</td></tr>" for a, u in ACCOUNTS.items())
                         + "</table>", "/main"), 40))
    s.append((bank_frame("조회", "<h2>거래내역 조회</h2><div class='form'>계좌 <input value='전체 계좌'> "
                         "조회기간 <input value='2026-12-17'> ~ <input value='2026-12-17'> <span class='btn'>조회</span></div>"
                         "<p style='color:#888'>조회 조건을 입력하세요.</p>", "/inquiry/tx"), 50))
    s.append((bank_frame("대출", "<h2>대출 현황</h2><table><tr><th>대출명</th><th>잔액</th><th>만기</th></tr>"
                         "<tr><td>운전자금대출</td><td class='r'>300,000,000</td><td>2027-06-30</td></tr></table>",
                         "/loan/status"), 15))
    s.append((bank_frame("조회", "<h2>거래내역 조회</h2><div class='form'>계좌 <input value='전체 계좌'> "
                         "조회기간 <input value='2026-12-17'> ~ <input value='2026-12-17'> <span class='btn'>조회</span>"
                         " <span class='btn gray'>엑셀 다운로드</span></div>" + bank_table(tx), "/inquiry/tx?d=20261217"), 25))
    s.append((bank_frame("조회", "<h2>거래내역 조회</h2>" + bank_table(tx, 12)
                         + "<div class='modal'><b>다운로드 완료</b><br><br>bank_20261217.xlsx (50건)<br><br>"
                           "<span class='btn'>확인</span></div>", "/inquiry/tx?d=20261217"), 20))
    s.append((excel_frame("bank_20261217.xlsx", ["거래내역"], "거래내역", cols, bank_rows), 35))
    dd = ("<div class='dd' style='left:820px;top:52px'><b>상태</b><hr style='margin:6px 0'>"
          "☐ (모두 선택)<br>☑ 완료<br>☐ 신청중<br>☐ 취소<br><br><span class='btn' style='background:#217346'>확인</span></div>")
    s.append((excel_frame("bank_20261217.xlsx", ["거래내역"], "거래내역", cols, bank_rows, "F1", "상태", dd), 25))
    s.append((excel_frame("bank_20261217.xlsx", ["거래내역"], "거래내역", cols, kept_rows, "F1", "상태",
                          "<p style='position:absolute;right:20px;bottom:8px;color:#555'>50개 중 42개의 레코드가 있습니다.</p>"), 60))
    s.append((excel_frame("bank_20261217.xlsx", ["거래내역"], "거래내역", cols + ["구분"], half, "G13", "", highlight_col=6), 200))
    s.append((excel_frame("bank_20261217.xlsx", ["거래내역"], "거래내역", cols + ["구분"], full, "G43", "가수금", highlight_col=6), 120))
    s.append((excel_frame("report_20261217.xlsx", ["입출금", "잔액"], "입출금", detail_h, [], "A2"), 15))
    s.append((excel_frame("report_20261217.xlsx", ["입출금", "잔액"], "입출금", detail_h, detail, "A2", "2026-12-17"), 85))
    s.append((excel_frame("report_20261217.xlsx", ["입출금", "잔액"], "잔액", summary_h, summary, "F2",
                          "=C2+D2-E2", highlight_col=5), 30))
    bal = "".join(f"<tr><td>{a}</td><td class='r'>{won(built['closing'][a])}</td></tr>" for a in ACCOUNTS)
    rep = "".join(f"<tr><td>{row[0]}</td><td class='r hl'>{won(row[5])}</td></tr>" for row in summary)
    s.append((page(
        "<div class='split'>"
        "<div class='bank' style='height:800px'><div class='bar'><div class='url'>https://corp.gasang-bank.example/inquiry/balance</div></div>"
        "<header>가상은행 기업뱅킹 <span class='on'>조회</span></header><main><h2>계좌 잔액 조회</h2>"
        f"<table><tr><th>계좌번호</th><th>현재 잔액</th></tr>{bal}</table></main></div>"
        "<div class='xl' style='height:800px'><div class='title'>report_20261217.xlsx - Excel</div>"
        "<div class='fx'><b>F3</b> <i>fx</i> =C3+D3-E3</div><div class='grid' style='padding:10px'>"
        f"<table><tr><td class='h'>계좌</td><td class='h'>당일잔액</td></tr>{rep}</table></div>"
        "<div class='tabs'><span>입출금</span><span class='on'>잔액</span></div></div>"
        "</div>"), 60))
    s.append((excel_frame("report_20261217.xlsx", ["입출금", "잔액"], "잔액", summary_h, summary, "A1", "",
                          "<div class='modal'><b>저장 완료</b><br><br>\\\\공유폴더\\재무\\자금일보\\report_20261217.xlsx</div>"), 15))
    return s


def find_browser() -> str:
    for c in CHROME_CANDIDATES:
        if Path(c).exists():
            return c
    sys.exit("Chrome or Edge not found. Edit CHROME_CANDIDATES.")


def render(screens: list[tuple[str, int]]) -> list[tuple[Path, int]]:
    browser = find_browser()
    SCREENS.mkdir(parents=True, exist_ok=True)
    out = []
    for i, (html, secs) in enumerate(screens):
        h, p = SCREENS / f"s{i:02d}.html", SCREENS / f"s{i:02d}.png"
        h.write_text(html, encoding="utf-8")
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1280,800",
                        f"--user-data-dir={FIX / '.chrome'}", f"--screenshot={p}", h.as_uri()],
                       check=True, capture_output=True)
        out.append((p, secs))
    return out


def make_video(frames: list[tuple[Path, int]]) -> int:
    lst = FIX / "frames.txt"
    lines = []
    for p, secs in frames:
        lines += [f"file '{p.as_posix()}'", f"duration {secs}"]
    lines.append(f"file '{frames[-1][0].as_posix()}'")
    lst.write_text("\n".join(lines), encoding="utf-8")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-vf", "fps=2,format=yuv420p", "-c:v", "libx264", str(FIX / "recording.mp4")], check=True)
    return sum(s for _, s in frames)


def main():
    if FIX.exists():
        shutil.rmtree(FIX)
    rng = random.Random(1217)
    tx = make_transactions(rng)
    built = build_files(tx)
    screens = build_screens(tx, built)
    frames = render(screens)
    total = make_video(frames)

    starts, t = [], 0
    for _, secs in screens:
        starts.append(t)
        t += secs
    markers = [
        {"t": starts[6] + 7, "type": "rule", "text": "완료 건만 자금일보에 넣음"},
    ]
    (FIX / "markers.json").write_text(json.dumps(markers, ensure_ascii=False, indent=2), encoding="utf-8")

    truth = {
        "task": {"name": "자금일보 - 은행 거래내역 정리", "goal": "매일 오전 경영진에게 계좌별 자금 현황 보고",
                 "output": "자금일보 입출금 시트와 잔액 시트"},
        "screen_starts_sec": starts,
        "noise": ["02:10 대출 현황 화면은 잘못 들어간 메뉴 (업무 아님)"],
        "rules": [
            "R1 상태 == 완료 인 거래만 반영 (신청중 6, 취소 2 제외)",
            "R2 적요에 '급여' → 구분 급여",
            "R3 적요에 '수수료' → 수수료, '카드' → 카드 결제",
            "R4 적요가 거래처 목록(서진물류, 그린오피스, 대명전자) → 거래처 지급",
            "R5 적요가 고객 목록(한빛상사, 다온테크, 미래물산) → 매출 입금",
            "R6 그 외 → 가수금",
            "R7 잔액 시트: 전일잔액 = 전일 자금일보 당일잔액, 입금/출금 = 계좌별 합계, 당일잔액 = 전일잔액 + 입금 - 출금",
            "R8 당일잔액을 은행 잔액과 대조 (화면에서만 확인 가능)",
        ],
    }
    (FIX / "ground_truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"fixture ready: {len(tx)} transactions, {len(built['kept'])} kept, video {total // 60}:{total % 60:02d}")


if __name__ == "__main__":
    main()
