"""구글 시트 '할 일 목록'을 가져와 변경 기록을 남기고 HTML 대시보드를 다시 만듭니다.

사용법
  python scripts/sync.py                 # 환경변수 SHEET_CSV_URL 에서 가져오기
  python scripts/sync.py --csv 파일.csv   # 로컬 CSV로 테스트

결과
  data/tasks.csv       최신 할 일 목록 (git 기록이 곧 수정 이력)
  data/changelog.json  사람이 읽을 수 있는 변경 내역
  CHANGELOG.md         같은 내용의 마크다운
  docs/index.html      대시보드
마지막 줄에 'SUMMARY=...' 를 출력하고, GITHUB_OUTPUT 이 있으면 summary 값을 씁니다.
"""
import argparse
import csv
import io
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DOCS = ROOT / "docs"
TEMPLATE = ROOT / "template" / "index.html"
KST = timezone(timedelta(hours=9))

FIELDS = ["브랜드", "분류", "세부 단계", "할 일", "거래처/채널", "담당", "시작일", "마감일", "상태", "비고", "출처"]
WATCH = ["분류", "세부 단계", "거래처/채널", "담당", "시작일", "마감일", "상태", "비고"]


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "dashboard-sync"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8-sig")


def norm_date(v: str) -> str:
    v = (v or "").strip()
    if not v:
        return ""
    m = re.match(r"^(\d{4})\D+(\d{1,2})\D+(\d{1,2})", v)
    if m:
        y, mo, d = map(int, m.groups())
        return f"{y:04d}-{mo:02d}-{d:02d}"
    return v


def parse(text: str) -> list[dict]:
    rows = list(csv.reader(io.StringIO(text)))
    head_i = next((i for i, r in enumerate(rows) if "브랜드" in r and "할 일" in r), None)
    if head_i is None:
        raise SystemExit("CSV에서 '브랜드', '할 일' 머리글을 찾지 못했어요. 게시한 탭이 '할 일 목록'인지 확인해 주세요.")
    head = [h.strip() for h in rows[head_i]]
    out = []
    for r in rows[head_i + 1:]:
        rec = {h: (r[i].strip() if i < len(r) else "") for i, h in enumerate(head)}
        if not rec.get("할 일"):
            continue
        t = {f: rec.get(f, "") for f in FIELDS}
        t["시작일"] = norm_date(t["시작일"])
        t["마감일"] = norm_date(t["마감일"])
        out.append(t)
    return out


def key(t: dict) -> str:
    return f'{t["브랜드"]} / {t["할 일"]}'


def load_prev() -> list[dict]:
    p = DATA / "tasks.csv"
    if not p.exists():
        return []
    with p.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def diff(prev: list[dict], cur: list[dict]) -> list[dict]:
    pm = {key(t): t for t in prev}
    cm = {key(t): t for t in cur}
    ch = []
    for k, t in cm.items():
        if k not in pm:
            ch.append({"type": "추가", "brand": t["브랜드"], "task": t["할 일"], "detail": f'상태 {t["상태"] or "-"}'})
            continue
        for f in WATCH:
            a, b = pm[k].get(f, ""), t.get(f, "")
            if a != b:
                ch.append({"type": "변경", "brand": t["브랜드"], "task": t["할 일"], "field": f,
                           "before": a, "after": b, "detail": f'{f}: {a or "(빈칸)"} → {b or "(빈칸)"}'})
    for k, t in pm.items():
        if k not in cm:
            ch.append({"type": "삭제", "brand": t["브랜드"], "task": t["할 일"], "detail": ""})
    return ch


def write_tasks(cur: list[dict]) -> None:
    DATA.mkdir(exist_ok=True)
    with (DATA / "tasks.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(cur)


def update_log(changes: list[dict], now: datetime, first_run: bool) -> list[dict]:
    p = DATA / "changelog.json"
    log = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    if first_run:
        log.insert(0, {"at": now.strftime("%Y-%m-%d %H:%M"), "changes": [
            {"type": "시작", "brand": "", "task": "대시보드 기록 시작", "detail": f"할 일 {len(changes)}건으로 시작"}]})
    elif changes:
        log.insert(0, {"at": now.strftime("%Y-%m-%d %H:%M"), "changes": changes})
    p.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    md = ["# 변경 기록", "", "구글 시트 '할 일 목록'에서 자동으로 기록됩니다. 최근 순서입니다.", ""]
    for e in log:
        md.append(f'## {e["at"]} (KST)')
        for c in e["changes"]:
            who = f'[{c["brand"]}] ' if c.get("brand") else ""
            md.append(f'- **{c["type"]}** {who}{c["task"]}' + (f' · {c["detail"]}' if c.get("detail") else ""))
        md.append("")
    (ROOT / "CHANGELOG.md").write_text("\n".join(md), encoding="utf-8")
    return log


def build_html(cur: list[dict], log: list[dict], now: datetime) -> None:
    DOCS.mkdir(exist_ok=True)
    payload = {"updated": log[0]["at"] if log else now.strftime("%Y-%m-%d %H:%M"), "tasks": cur, "log": log[:30]}
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", data)
    (DOCS / "index.html").write_text(html, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", help="로컬 CSV 파일 (테스트용)")
    ap.add_argument("--now", help="기준 시각 YYYY-MM-DDTHH:MM (테스트용)")
    a = ap.parse_args()
    if a.csv:
        text = Path(a.csv).read_text(encoding="utf-8-sig")
    else:
        url = os.environ.get("SHEET_CSV_URL", "").strip()
        cfg = ROOT / "sheet_url.txt"
        if not url and cfg.exists():
            url = cfg.read_text(encoding="utf-8").strip()
        if not url:
            raise SystemExit("시트 주소가 없어요. 저장소의 sheet_url.txt 에 '웹에 게시' CSV 주소를 넣어 주세요.")
        text = fetch(url)
    now = datetime.fromisoformat(a.now).replace(tzinfo=KST) if a.now else datetime.now(KST)

    cur = parse(text)
    prev = load_prev()
    first_run = not (DATA / "changelog.json").exists()
    changes = diff(prev, cur)
    write_tasks(cur)
    log = update_log(cur if first_run else changes, now, first_run)
    build_html(cur, log, now)

    if first_run:
        summary = f"기록 시작: 할 일 {len(cur)}건"
    elif changes:
        kinds = {}
        for c in changes:
            kinds[c["type"]] = kinds.get(c["type"], 0) + 1
        summary = ", ".join(f"{k} {v}건" for k, v in kinds.items())
    else:
        summary = ""
    print("SUMMARY=" + summary)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"summary={summary}\n")


if __name__ == "__main__":
    sys.exit(main())
