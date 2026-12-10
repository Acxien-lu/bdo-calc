"""검은사막 한국 서버 거래소 시세를 받아 data/prices.json 으로 저장하는 스크립트.

- 레시피 정리본(+수정 파일)에 나오는 모든 아이템의 시세를 하나씩 조회한다.
- 어제 저장한 값이 있으면 누적 거래량의 차이로 '하루 거래량'을 계산한다.
- 파이썬 기본 기능만 사용하므로 따로 설치할 것이 없다.
"""
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

from recipes import load_recipes, price_ids

ROOT = Path(__file__).resolve().parent.parent
OUT_FILE = ROOT / "data" / "prices.json"
URL = "https://trade.kr.playblackdesert.com/Trademarket/GetWorldMarketSubList"
KST = timezone(timedelta(hours=9))


def fetch_one(item_id):
    """아이템 하나의 시세를 조회한다. 거래소에 없는 아이템이면 None."""
    body = json.dumps({"keyType": 0, "mainKey": item_id}).encode()
    req = urllib.request.Request(
        URL,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "BlackDesert"},
    )
    with urllib.request.urlopen(req, timeout=20) as res:
        data = json.loads(res.read().decode("utf-8"))
    msg = data.get("resultMsg") or ""
    if data.get("resultCode") != 0 or not msg or msg == "0":
        return None
    # 응답 모양: "아이템ID-최소강화-최대강화-기준가-매물수-누적거래량-하한가-상한가-최근거래가-최근거래시각|"
    first = msg.split("|")[0].split("-")
    if len(first) < 10:
        return None
    return {
        "price": int(first[3]),        # 기준가
        "stock": int(first[4]),        # 현재 매물 수
        "total": int(first[5]),        # 누적 거래량
        "min": int(first[6]),          # 가격 하한
        "max": int(first[7]),          # 가격 상한
        "last": int(first[8]),         # 최근 거래가
        "last_time": int(first[9]),    # 최근 거래 시각(초 단위)
    }


def main():
    items = [{"id": i, "name": n} for i, n in sorted(price_ids(load_recipes()).items())]
    old, base_time = {}, None
    if OUT_FILE.exists():
        old_file = json.loads(OUT_FILE.read_text(encoding="utf-8"))
        old, base_time = old_file.get("items", {}), old_file.get("base_time")
    now = int(time.time())
    # 하루 거래량 계산법: '기준 시점'의 누적 거래량과 지금의 차이를 24시간 분량으로 환산한다.
    #  - 기준 시점에서 3시간이 안 지났으면 계산하지 않고 이전 값을 유지한다(수동 실행 대비).
    #  - 20시간 이상 지났으면 계산한 뒤 기준 시점을 지금으로 옮긴다.
    hours = (now - base_time) / 3600 if base_time else None
    rotate = hours is None or hours >= 20

    result, missing, errors = {}, [], []
    for it in items:
        item_id, name = it["id"], it["name"]
        try:
            info = fetch_one(item_id)
        except Exception as e:  # 접속 실패 등
            errors.append(f"{name}({item_id}): {e}")
            info = None
        else:
            if info is None:
                missing.append(f"{name}({item_id})")
        if info is None:
            # 이번에 못 받았으면 어제 값을 그대로 둔다
            if str(item_id) in old:
                result[str(item_id)] = old[str(item_id)]
            continue
        prev = old.get(str(item_id))
        info["name"] = name
        base_total = prev.get("base_total") if prev else None
        if hours is not None and hours >= 3 and base_total is not None:
            info["vol_day"] = round((info["total"] - base_total) / hours * 24)
        else:
            info["vol_day"] = prev.get("vol_day") if prev else None
        info["base_total"] = info["total"] if rotate or base_total is None else base_total
        result[str(item_id)] = info
        time.sleep(0.3)  # 거래소 서버에 부담을 주지 않도록 잠깐 쉰다

    print(f"조회 {len(items)}개 / 성공 {len(items) - len(missing) - len(errors)}개")
    if missing:
        print("거래소에 없는 아이템:", ", ".join(missing))
    if errors:
        print("접속 오류:", *errors, sep="\n  ")
    if len(errors) == len(items):
        print("전부 실패했습니다. 기존 파일을 그대로 둡니다.")
        sys.exit(1)

    out = {"updated": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
           "base_time": now if rotate else base_time, "items": result}
    OUT_FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("저장 완료:", OUT_FILE.name, out["updated"])


if __name__ == "__main__":
    main()
