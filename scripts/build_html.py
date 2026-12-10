"""레시피 정리본과 시세를 src/template.html 안에 넣어 index.html 한 파일로 만든다."""
import json
from pathlib import Path

from recipes import GRAIN_IDS, load_recipes

ROOT = Path(__file__).resolve().parent.parent


def main():
    recipes = load_recipes()   # 정리본 + 수정 파일(data/overrides.json)
    prices = json.loads((ROOT / "data" / "prices.json").read_text(encoding="utf-8"))
    # 화면에 필요한 값만 추려서 파일을 가볍게 한다
    slim = {k: {"price": v["price"], "stock": v["stock"], "vol_day": v.get("vol_day")}
            for k, v in prices["items"].items()}
    # 말린 물고기 평균가: 거래소에 올라와 있는 모든 말린 물고기 기준가의 평균
    dried_file = ROOT / "data" / "dried_ids.json"
    dried_ids = json.loads(dried_file.read_text(encoding="utf-8")) if dried_file.exists() else []
    dp = [prices["items"][str(i)]["price"] for i in dried_ids
          if str(i) in prices["items"] and prices["items"][str(i)]["price"] > 0]
    if dp:
        slim["dried"] = {"price": round(sum(dp) / len(dp)), "stock": 10**9, "vol_day": None,
                         "src": f"말린 물고기 {len(dp)}종 평균"}
        print("말린 물고기 평균가:", slim["dried"]["price"], "/", len(dp), "종 / 중앙값", sorted(dp)[len(dp) // 2])
    grains = GRAIN_IDS
    data = (
        "const GRAIN_IDS = " + json.dumps(grains, ensure_ascii=False) + ";\n"
        "const UPDATED = " + json.dumps(prices["updated"]) + ";\n"
        "const RECIPES = " + json.dumps(recipes, ensure_ascii=False, separators=(",", ":")) + ";\n"
        "const PRICES = " + json.dumps(slim, ensure_ascii=False, separators=(",", ":")) + ";"
    ).replace("</", "<\\/")
    html = (ROOT / "src" / "template.html").read_text(encoding="utf-8").replace("/*__DATA__*/", data)
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    print("index.html 생성:", len(html) // 1024, "KB / 시세 기준", prices["updated"])


if __name__ == "__main__":
    main()
