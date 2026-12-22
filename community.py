"""Public product calendars. Keep each publisher's local calendar date."""
import json
import re
import unicodedata
from datetime import date, datetime
from urllib.parse import urlencode

COLLECTIONS = {
    "dgm_sc": 15, "dgm_default": 16, "gundam_sc": 36, "gundam_jp": 37,
    "op_sc": 8, "op_default": 6, "lol_default": 35, "ygo_sc": 32, "ygo_ocg": 2,
}
DCG = "DCG小助手"
POKE = "POKECOLOR"
WIKI = "Yugipedia"
OFFICIAL = "官网"


def row(ident, name, day, kind, url, code):
    return dict(id=str(ident), name=name.strip(), day=day, kind=kind, url=url, code=code)


def digica(game, get):
    lang = "chs" if game == "dgm_sc" else "ja"
    year = date.today().year
    for period in (year - 1, year, "recent"):
        url = f"https://api.digicamoe.com/api/cdb/schedule?period={period}&language={lang}"
        for item in get(url).json()["data"]["list"]:
            tags = [t[2] for t in item["tags"]]
            if item["language"] != lang or "商品" not in tags:
                continue
            raw = item["date_text"]
            if re.fullmatch(r"\d{4}年\d{1,2}月", raw):
                day = datetime.strptime(raw, "%Y年%m月").strftime("%Y-%m")
            elif re.fullmatch(r"\d{4}-\d\d-\d\d", raw):
                day = date.fromisoformat(raw).isoformat()
            else:
                continue
            pack = item.get("package") or {}
            name = item["name"]
            match = re.match(r"([A-Z]+-?\d+)\b\s*", name)
            code = match[1] if match else (pack.get("pack_prefix") or "").removesuffix("CN")
            title = pack.get("pack_name") or (name[match.end():] if match else name)
            yield row(item["id"], title or name, day, " · ".join(tags[1:]),
                      "https://app.digicamoe.cn/schedule", code)


def pokecolor(game, get):
    collection = COLLECTIONS[game]
    base = f"https://pokecolor.com/collection/{collection}"
    body = get(base).text
    # Nuxt stores references into a flat array. Rendered HTML can be a day
    # early when the server converts midnight +08:00 to UTC.
    payload = re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    if not payload:
        raise ValueError("图鉴数据缺失")
    values = json.loads(payload[1])
    lang = "简中" if game.endswith("_sc") or game == "lol_default" else "日文"
    for obj in values:
        if not isinstance(obj, dict) or "sale_date" not in obj:
            continue
        item = {k: values[v] if v >= 0 else None for k, v in obj.items()}
        if item["card_type_language"] != lang or not item["sale_date"]:
            continue
        if re.search(r"[（(]英文版?[）)]|[+＋]1扩张包", item["name"]):
            continue
        if item["box_type"] not in ("预组", "扩充包", "补充包"):
            continue
        day = date.fromisoformat(item["sale_date"][:10]).isoformat()
        code = re.sub(r"\(\d+\)$", "", item["number"] or "")
        yield row(item["id"], item["name"], day, item["box_type"],
                  f'{base}/{int(item["id"])}', code)


def yugipedia(codes, get):
    codes = sorted({c for c in codes if re.fullmatch("[A-Z0-9]{4}", c)})
    for i in range(0, len(codes), 25):
        batch = codes[i:i+25]
        params = dict(action="query", titles="|".join(batch), redirects=1,
                      prop="revisions", rvprop="content", rvslots="main", format="json")
        query = get("https://yugipedia.com/api.php?" + urlencode(params)).json()["query"]
        aliases = {r["to"]: r["from"] for r in query.get("redirects", [])}
        for page in query["pages"].values():
            code = aliases.get(page["title"], page["title"])
            if code not in batch or not page.get("revisions"):
                continue
            text = page["revisions"][0]["slots"]["main"]["*"]
            fields = dict(re.findall(r"(?m)^\|[ \t]*sc_(name|release_date)[ \t]*=[ \t]*(.*)$", text))
            name = fields.get("name", "").strip()
            raw = fields.get("release_date", "").split("<ref")[0].strip()
            if not name or any(c in name for c in "{}[]<"):
                continue
            try:
                day = datetime.strptime(raw, "%B %d, %Y").date().isoformat()
            except ValueError:
                continue
            yield row(code, name, day, "简中商品",
                      f'https://yugipedia.com/?curid={int(page["pageid"])}', code)


def normal_name(name):
    name = unicodedata.normalize("NFKC", name).lower()
    name = re.sub(r"游☆?戏☆?王(?:\s*公式卡片游戏\s*决斗怪兽)?|简体中文版|航海王卡牌对战|^(特别)?[补補]充包", "", name)
    name = re.sub(r"[^a-z0-9\u3040-\u9fff]", "", name)
    return {"世界最強的戰士": "最强斗士", "女主角版vol2": "onepieceheroineseditionvol2"}.get(name, name)


def merge(sources):
    rows, codes, names = [], {}, {}
    for source in (OFFICIAL, DCG, WIKI, POKE):
        result = sources.get(source, {})
        for item in result.get("items", []):
            code = re.sub(r"[- ]", "", item["code"].upper())
            name = normal_name(item["name"])
            target = codes.get(code) or names.get(name)
            if target and (any(s["source"] == source for s in target["refs"])
                           or (code and target["code"] and code not in codes)):
                target = None
            if not target:
                target = dict(item, id=source + ":" + item["id"], refs=[], source=source)
                rows.append(target)
            target["refs"].append(dict(source=source, day=item["day"], url=item["url"],
                                       cached=bool(result.get("error"))))
            if code:
                codes.setdefault(code, target)
                target["code"] = target["code"] or item["code"]
            if len(name) >= 3 and name != "标题未定":
                names.setdefault(name, target)
            day = item["day"]
            if not day.startswith(target["day"]) and not target["day"].startswith(day):
                target["conflict"] = True
            elif len(day) > len(target["day"]):
                target.update(day=day, source=source, url=item["url"])
    return rows
