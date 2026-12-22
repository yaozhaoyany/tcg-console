import json, threading, re, html
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from urllib.parse import urljoin, urlsplit
import httpx
from community import COLLECTIONS, OFFICIAL, DCG, WIKI, POKE, digica, pokecolor, yugipedia, merge

RIOT = "https://playriftbound.com/zh-cn/news/announcements/"
SOURCES = {
    "dgm_sc": "https://www.digimoncard.cn/shopinfo",
    "dgm_default": "https://digimoncard.com/products/",
    "gundam_sc": "https://gundam-gcg.cn/productslist",
    "gundam_jp": "https://www.gundam-gcg.com/jp/products/list.php",
    "ygo_sc": "https://www.yugioh-card-cn.com/commodity",
    "ygo_ocg": "https://www.yugioh-card.com/japan/products/",
    "op_sc": "https://www.onepiece-cardgame.cn/products",
    "op_default": "https://www.onepiece-cardgame.com/products/",
    "lol_default": RIOT + "august-2026-roadmap/",
}
WIND = "https://webadmin.windoent.com/front/"


def clean(s):
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", s or "")).split())


def released(raw):
    m = re.search(r"(\d{4})[年./-]\s*(\d{1,2})(?:[月./-]\s*(\d{1,2}))?", raw or "")
    if not m:
        return ""
    y, month, d = m.groups()
    try:
        return date(int(y), int(month), int(d or 1)).isoformat()[: 10 if d else 7]
    except ValueError:
        return ""


def product(game, ident, title, raw, kind="", link="", code=""):
    title = clean(title)
    match = re.search(r"[【\[]\s*([A-Za-z0-9-]+)\s*[\]】]", title)
    if match:
        code = match[1]
        title = title.replace(match[0], "").strip() or code
    base = SOURCES[game]
    url = urljoin(base, html.unescape(link or ""))
    if urlsplit(url).netloc != urlsplit(base).netloc or not url.startswith("https://"):
        url = base
    return dict(
        id=str(ident),
        name=title,
        day=released(raw),
        kind=clean(kind),
        url=url,
        code=code,
    )


def chinese(game, get):
    if game == "dgm_sc":
        for x in get(
            "https://dtcgweb-api.digimoncard.cn/product/productinfomanage/cachelist"
        ).json()["list"]:
            # The official list displays YYYY-MM, even when postTime has a timestamp.
            yield product(
                game,
                x["id"],
                x["name"],
                (x["postTime"] or "")[:7],
                x["productType"],
                "/info?id=" + str(x["id"]),
            )
    elif game == "op_sc":
        for x in get(WIND + "op-public/products/productsinfo/webList").json()["list"]:
            yield product(
                game,
                x["id"],
                x["name"],
                x["saleTime"],
                x["typeName"],
                "/products/detail?id=" + str(x["id"]) + "&type=" + str(x["type"]),
            )
    elif game == "gundam_sc":
        for page in range(1, 51):
            data = get(
                WIND
                + f"gd-public/web/sec/goods/goods-list?pageNum={page}&pageSize=12&classifyId=0&classifyIdName=ALL"
            ).json()["data"]
            for x in data["list"]:
                yield product(
                    game,
                    x["id"],
                    x["name"],
                    x["saleTime"],
                    x["goodsCalssifyName"],
                    "/productsdetail?id=" + str(x["id"]),
                )
            if page >= data["pages"]:
                break
    elif game == "ygo_sc":
        for page in range(1, 51):
            data = get(
                WIND + f"yxw-public/goods/goods/webList?page={page}&limit=10&type="
            ).json()
            entries = data["page"]["list"]
            for x in (data.get("top", []) if page == 1 else []) + entries:
                if re.search("简体中文|简中版", x["name"]):
                    yield product(game, x["id"], x["name"], x["pubDate"], x["typeStr"])
            if page >= data["page"]["totalPage"] or older(
                [released(x["pubDate"]) for x in entries]
            ):
                break


def older(days):
    return days and all(d and d[:4] < str(date.today().year - 1) for d in days)


def field(block, pattern):
    m = re.search(pattern, block, re.S)
    return m[1] if m else ""


def japanese(game, get):
    base = SOURCES[game]
    for page in range(1, 51):
        source = get(base + ("" if page == 1 else "?page=" + str(page))).text
        days = []
        if game == "ygo_ocg":
            for block in re.findall(r"p\[\d+\]\s*=\s*(\{.*?\});", source):

                def value(key):
                    return field(block, '"' + key + r'"\s*:\s*"([^"]*)"')

                url = value("url")
                code = url.upper() if re.fullmatch("[a-z0-9]{4}", url) else ""
                yield product(
                    game,
                    value("id"),
                    value("title"),
                    value("release-date"),
                    value("class-name"),
                    "?id=" + value("id"),
                    code,
                )
            return
        marker = {
            "dgm_default": "<article ",
            "op_default": '<li class="linkListColBox"',
            "gundam_jp": '<div class="productsDetail"',
        }[game]
        for chunk in source.split(marker)[1:]:
            if game == "dgm_default":
                link = field(chunk, 'data-url="([^"]+)"')
                title = field(chunk, 'class="prodname">(.*?)</h4>')
                raw = field(
                    chunk, r'class="release"[^>]*>.*?発売日\s*</dt>.*?<dd>(.*?)</dd>'
                )
                kind = field(chunk, 'genrename">(.*?)</p>')
            elif game == "op_default":
                link = field(chunk, 'href="([^"]+)"')
                title = field(chunk, 'class="linkListColTitle">(.*?)</h4>')
                raw = clean(field(chunk, 'class="linkListColDate">.*?発売日(.*?)</p>'))
                kind = field(chunk, 'class="linkListColCat">(.*?)</span>')
            else:
                link = field(chunk, 'href="([^"]+)"')
                title = field(chunk, 'class="cardTit">(.*?)</div>')
                raw = clean(field(chunk, "発売日</dt>.*?<dd[^>]*>(.*?)</dd>"))
                kind = field(chunk, 'class="cardCategory">(.*?)</span>')
            if title:
                row = product(game, link or title, title, raw, kind, link)
                days.append(row["day"])
                yield row
        if not days:
            raise ValueError("官网商品列表未解析")
        if (
            game == "dgm_default"
            or older(days)
            or not re.search(r"[?;]page=" + str(page + 1) + '"', source)
        ):
            break


def riot(get):
    def article(url):
        return clean(re.sub(r"<(script|style).*?</\1>", "", get(url).text, flags=re.S))

    def roadmap(url):
        text = article(url)
        year = field(text, r"(\d{4})年(?:前两个系列|系列发行计划)")
        if not year:
            return
        for month, block in re.findall(
            r"(?:^| )([一二三四五六七八九十]+)月 (.*?)(?= [一二三四五六七八九十]+月 |$)",
            text,
        ):
            for d, name in re.findall(
                r"(?:^| )(\d{1,2})日\s*[-–]\s*“([^”]+)”发售", block
            ):
                n = "一 二 三 四 五 六 七 八 九 十 十一 十二".split().index(month) + 1
                yield product(
                    "lol_default",
                    name,
                    name,
                    f"{year}-{n}-{d}",
                    "官方路线图 · 计划",
                    url,
                )

    yield from roadmap(SOURCES["lol_default"])
    # Follow new roadmaps linked by the official Chinese news index, oldest first.
    index = get(urljoin(RIOT, "../")).text
    paths = re.findall(
        r'href="(/zh-cn/news/announcements/[a-z0-9-]*roadmap[a-z0-9-]*/?)"', index
    )
    for path in reversed(list(dict.fromkeys(paths))):
        url = urljoin(RIOT, path)
        if url.rstrip("/") != SOURCES["lol_default"].rstrip("/"):
            yield from roadmap(url)
    for slug, name, code in [
        ("the-radiance-overview", "辉耀群星", "RAD"),
        ("the-vendetta-overview", "化神争锋", "VEN"),
    ]:
        url = RIOT + slug + "/"
        text = article(url)
        raw = field(text, r"发布\s*：\s*(\d{4}年\d+月\d+日).{0,18}中文版同步发售")
        if not raw:
            md = field(text, r"正式发售：\s*英文版和中文版为(\d+月\d+日)")
            if md:
                raw = field(text, r"(\d{4})-\d\d-\d\dT") + "年" + md
        if raw:
            yield product("lol_default", name, name, raw, "官方系列公告", url, code)


def official(g, get):
    game = g["id"]
    if game not in SOURCES:
        raise ValueError("尚未接入官网")

    if game == "lol_default":
        return riot(get)
    if game.endswith("_sc"):
        return chinese(game, get)
    return japanese(game, get)


def release_type(game, item, ocg_types):
    kind, name, code = item["kind"], item["name"], item["code"]
    # Some catalogues list gift boxes and collectible sets as decks or packs.
    if re.search(
        r"礼盒|禮盒|牌組盒|卡套|桌垫|纪念套装|限定套装|决斗套装|决斗万全套组|豪華卡牌收藏"
        r"|スペシャルセット|スリーブ|プレイマット|プロテクター", name
    ):
        return None
    if game.startswith("gundam_") and re.match(r"^(SC|PC|PB|EVX)\d", code):
        return None
    if game.startswith("ygo_"):
        if kind in ("基本パック", "补充包"):
            return "扩展" if "时光飞越包" in name else "数字盒"
        if kind in ("主题卡组", "構築済みデッキ", "预组", "构筑"):
            return "构筑"
        if kind in ("系列补充包", "特殊包", "コンセプトパック", "スペシャルパック"):
            return "扩展"
        if kind in ("简中商品", "扩充包"):
            # Wiki and collection listings don't distinguish core sets.
            if code in ocg_types:
                return ocg_types[code]
            if re.fullmatch(r"(SD|SR|CH)\d\d", code):
                return "构筑"
            if kind == "扩充包":
                return "扩展"
        return None
    if kind in ("基本卡组", "卡组", "构筑", "预组", "デッキ", "構築済みデッキ"):
        return "构筑"
    if kind in ("补充包", "扩充包", "拡張パック", "ブースター"):
        return "补充包"
    if game.startswith("dgm_") and re.fullmatch(r"LM-?\d+", code):
        return "补充包"
    if game == "lol_default" and kind.startswith(("官方路线图", "官方系列公告")):
        return None if "试炼之地" in name else "补充包"
    return None


def restrict_feed(game, feed, ocg_types):
    items = []
    for item in feed.get("items", []):
        category = release_type(game, item, ocg_types)
        if category:
            items.append(dict(item, type=category))
    return dict(feed, items=items)


def code_types(result):
    items = result.get("items", [])
    return {x["code"]: x["type"] for x in items if x["code"]}


def read_source(loader, previous):
    try:
        rows = {x["id"]: x for x in loader() if x["name"] and x["day"]}
        if not rows:
            raise ValueError("未解析到发售日期")
        return dict(items=list(rows.values()), updated=datetime.now().isoformat(timespec="seconds"))
    except Exception as e:
        msg = ("HTTP " + str(e.response.status_code)
               if isinstance(e, httpx.HTTPStatusError)
               else str(e) if type(e) == ValueError else "目录读取失败")
        return dict(previous, error=msg)


class Calendar:
    def __init__(self, jh, local):
        self.config = jh / "collection-config.json"
        self.file = local / "official-releases.json"
        self.lock = threading.Lock()
        self.progress = None
        self.data = (
            json.loads(self.file.read_text("utf8")) if self.file.exists() else {}
        )

        # Reapply scope to legacy caches before they can be served or reused on failure.
        for game in sorted(self.data, key=lambda key: key == "ygo_sc"):
            result = self.data[game]
            sources = result.get("feeds", {OFFICIAL: result})
            ocg = code_types(self.data.get("ygo_ocg", {})) if game == "ygo_sc" else {}
            feeds = {}
            for key, feed in sources.items():
                feeds[key] = restrict_feed(game, feed, ocg)
                if game == "ygo_ocg" and key == OFFICIAL:
                    ocg = code_types(feeds[key])
            self.data[game] = dict(result, feeds=feeds, items=merge(feeds))

    def save(self):
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False), "utf8")
        tmp.replace(self.file)

    def games(self):
        return [
            g
            for g in json.loads(self.config.read_text("utf-8-sig"))["games"]
            if g["enabled"] and g["packs"]
        ]

    def refresh(self, reserved=False):
        if not reserved and not self.lock.acquire(False):
            return
        try:
            games = self.games()
            self.progress = 0
            with httpx.Client(timeout=15) as client, ThreadPoolExecutor(4) as pool:
                def get(url):
                    return client.get(url, follow_redirects=True).raise_for_status()

                def one(g):
                    game = g["id"]
                    old = self.data.get(game, {})
                    previous = old.get("feeds", {OFFICIAL: old})
                    feeds = {}
                    ocg = code_types(self.data.get("ygo_ocg", {})) if game == "ygo_sc" else {}

                    def add(key, loader):
                        result = read_source(loader, previous.get(key, {}))
                        feeds[key] = restrict_feed(game, result, ocg)

                    add(OFFICIAL, lambda: official(g, get))
                    if game == "ygo_ocg":
                        ocg = code_types(feeds[OFFICIAL])
                    if game.startswith("dgm_"):
                        add(DCG, lambda: digica(game, get))
                    if game in COLLECTIONS:
                        add(POKE, lambda: pokecolor(game, get))
                    if game == "ygo_sc":
                        codes = {p["number"].split("(")[0] for p in g["packs"]
                                 if isinstance(p, dict) and p.get("number")}
                        codes.update(x["code"] for x in feeds[POKE].get("items", []))
                        # Japanese codes only identify candidate pages, never dates.
                        codes.update(x["code"] for x in self.data.get("ygo_ocg", {}).get("items", [])
                                     if not older([x["day"]]))
                        add(WIKI, lambda: yugipedia(codes, get))
                    return dict(feeds=feeds, items=merge(feeds),
                                updated=max(f.get("updated", "") for f in feeds.values()),
                                error="、".join(k + " " + f["error"] for k, f in feeds.items() if f.get("error")))

                # Resolve the OCG catalogue before looking up Simplified Chinese editions.
                primary = [g for g in games if g["id"] != "ygo_sc"]
                for g, result in zip(primary, pool.map(one, primary)):
                    self.data[g["id"]] = result
                    self.progress += 1
                for g in games:
                    if g["id"] == "ygo_sc":
                        self.data[g["id"]] = one(g)
                        self.progress += 1
            self.save()
        finally:
            self.progress = None
            self.lock.release()


def install(app, jh, local):
    cal = Calendar(jh, local)

    @app.get("/api/calendar")
    def listing():
        return dict(
            progress=cal.progress,
            games=[
                dict(
                    id=g["id"],
                    name=g["name"],
                    source=SOURCES.get(g["id"]),
                    **{k: v for k, v in cal.data.get(g["id"], {}).items() if k != "feeds"},
                )
                for g in cal.games()
            ],
        )

    @app.post("/api/calendar/refresh")
    def refresh():
        if cal.lock.acquire(False):
            cal.progress = 0
            threading.Thread(
                target=cal.refresh, kwargs={"reserved": True}, daemon=True
            ).start()
        return {"started": True}
