"""레시피 정리본(data/recipes.json)을 읽고, 수정 파일(data/overrides.json)을 덮어 적용한다.

data/overrides.json 에 적을 수 있는 것:
  "고정 가격"        : {"재료 이름": 가격}                → 그 재료는 시세 대신 이 가격으로 계산
  "결과물 수"        : {"품목 이름": 1회 평균 개수}        → '결과물 수 추정' 표시도 사라짐
  "재료 이름 변경"    : {"옛 이름": "현재 이름"}            → 패치로 이름이 바뀐 재료
  "레시피 교체·추가"  : [ {품목 하나의 레시피 전체} , ... ]  → 같은 이름이 있으면 교체, 없으면 추가
      예) {"이름": "새 요리", "구분": "요리", "아이템ID": 12345, "결과물 수": 3.42,
           "재료": [{"이름": "밀가루", "아이템ID": 7101, "수량": 3}]}
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 빻아서 가루로 만들 수 있는 곡물과 아이템ID
GRAIN_IDS = {"밀": 7001, "보리": 7002, "감자": 7003, "고구마": 7004, "옥수수": 7005, "테프": 7022}


def load_recipes():
    recipes = json.loads((ROOT / "data" / "recipes.json").read_text(encoding="utf-8"))
    f = ROOT / "data" / "overrides.json"
    ov = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}

    # 1) 레시피 교체·추가
    for new in ov.get("레시피 교체·추가", []):
        rc = {
            "id": new["아이템ID"], "name": new["이름"], "cat": new["구분"],
            "supply": new.get("수급", ""), "hard": "", "yield": new.get("결과물 수", 3.42 if new["구분"] == "요리" else 3.25),
            "est": "결과물 수" not in new, "shop_sell": None,
            "box": new.get("황납 상자", ""), "box_qty": new.get("상자당 수량"), "box_value": new.get("황납 개당 가치"),
            "lv": new.get("그릇 재료 레벨", ""), "lv_rank": new.get("그릇 재료 레벨 순위"),
            "mats": [{"name": m["이름"], "id": m.get("아이템ID"), "qty": m["수량"], "sheet_price": m.get("상점가"),
                      "supply": "", "shop": "상점가" in m,
                      "alts": [{"name": a["이름"], "id": a.get("아이템ID")} for a in m.get("대체", [])]}
                     for m in new["재료"]],
            "other": "",
        }
        recipes = [r for r in recipes if r["name"] != rc["name"]] + [rc]

    # 이름 → 아이템ID 표 (이름을 바꿀 때 새 이름의 ID를 찾는 데 쓴다)
    name_id = {r["name"]: r["id"] for r in recipes}
    for r in recipes:
        for m in r["mats"]:
            for x in [m] + m["alts"]:
                if isinstance(x.get("id"), int):
                    name_id.setdefault(x["name"], x["id"])
    name_id.update(GRAIN_IDS)

    renames, fixed, yields = ov.get("재료 이름 변경", {}), ov.get("고정 가격", {}), ov.get("결과물 수", {})
    for r in recipes:
        if r["name"] in yields:               # 2) 결과물 수
            r["yield"] = yields[r["name"]]
            r["est"] = False
        for m in r["mats"]:
            if m["name"] in renames:          # 3) 재료 이름 변경
                m["name"] = renames[m["name"]]
                m["id"] = name_id.get(m["name"])
                m["sheet_price"], m["shop"] = None, False
                m["alts"] = [a for a in m["alts"] if a["name"] != m["name"]]
            m["alts"] = [a for a in m["alts"] if a["name"] not in renames]
            if m["name"] in fixed:            # 4) 고정 가격
                m["sheet_price"], m["fixed"] = fixed[m["name"]], True
    return recipes


def price_ids(recipes):
    """시세를 받아야 하는 아이템 {아이템ID: 이름}: 결과물, 재료, 대체 재료, 곡물, 말린 물고기 전 종류."""
    ids = {}
    for r in recipes:
        ids[r["id"]] = r["name"]
        for m in r["mats"]:
            for x in [m] + m["alts"]:
                if isinstance(x.get("id"), int):
                    ids[x["id"]] = x["name"]
    for n, i in GRAIN_IDS.items():
        ids[i] = n
    f = ROOT / "data" / "dried_ids.json"
    if f.exists():
        for i in json.loads(f.read_text(encoding="utf-8")):
            ids.setdefault(i, "말린 물고기")
    return ids
