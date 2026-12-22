import json, unittest, tempfile
from pathlib import Path
from unittest.mock import Mock
from releases import Calendar, released, japanese, chinese, riot, SOURCES


class OfficialTests(unittest.TestCase):
    def test_config_and_cache(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / "releases.json").write_text('{"old":1}')
            games = [
                dict(enabled=True, packs=[1]),
                dict(enabled=False, packs=[2]),
                dict(enabled=True, packs=[]),
            ]
            (p / "collection-config.json").write_text(json.dumps(dict(games=games)))
            c = Calendar(p, p)
            self.assertEqual(c.data, {})
            self.assertEqual(c.games(), games[:1])

    def test_dates(self):
        self.assertEqual(released("2027年3月"), "2027-03")
        self.assertEqual(released("2027.2.27"), "2027-02-27")
        self.assertFalse(released("2027年2月29日"))

    def test_no_shipping(self):
        body = '<article data-url="deck/"><h4 class="prodname">Test【ST-27】</h4><dl class="release"><dt>発送時期</dt><dd>2027年3月</dd></dl></article>'
        rows = list(
            japanese(
                "dgm_default",
                lambda _: Mock(text=body + body.replace("発送時期", "発売日")),
            )
        )
        self.assertEqual([x["day"] for x in rows], ["", "2027-03"])

    def test_chinese_top(self):
        x = dict(id=1, name="A（简体中文版）", pubDate="2027年1月1日", typeStr="补充包")
        r = Mock()
        r.json.return_value = dict(
            top=[x], page=dict(totalPage=1, list=[dict(x, name="A")])
        )
        self.assertEqual(len(list(chinese("ygo_sc", lambda _: r))), 1)

    def test_roadmap(self):
        def get(url):
            return Mock(
                text="2027年前两个系列 一月 22日 - “测试”售前现开赛 29日 - “测试”发售 二月 待定"
                if url == SOURCES["lol_default"]
                else ""
            )

        self.assertEqual([x["day"] for x in riot(get)], ["2027-01-29"])


class CommunityTests(unittest.TestCase):
    def test_digica_filters_and_month(self):
        from community import digica
        item = dict(id=1, name="BT-29 标题未定", date_text="2027年05月",
                    language="chs", tags=[["", "", "商品"]])
        def get(url):
            r = Mock()
            r.json.return_value = {"data": {"list": [
                item, dict(item, language="ja"), dict(item, tags=[["", "", "活动"]])
            ] if "recent" in url else []}}
            return r
        rows = list(digica("dgm_sc", get))
        self.assertEqual([(r["code"], r["day"]) for r in rows], [("BT-29", "2027-05")])

    def test_pokecolor_local_day(self):
        from community import pokecolor
        values = [dict(id=1, name=2, number=3, box_type=4, sale_date=5,
                       card_type_language=6), 42, "测试", "ST-37", "预组",
                  "2026-12-19T00:00:00+08:00", "简中"]
        def get(url):
            return Mock(text='<script id="__NUXT_DATA__">' + json.dumps(values) + "</script>")
        self.assertEqual(next(pokecolor("op_sc", get))["day"], "2026-12-19")
        self.assertFalse(list(pokecolor("op_default", get)))

    def test_only_simplified_chinese(self):
        from community import yugipedia
        def page(title, content):
            return dict(title=title, pageid=1, revisions=[{"slots": {"main": {"*": content}}}])
        r = Mock()
        base = "| sc_name = 测试\n| ja_release_date = May 8, 2026\n"
        r.json.return_value = dict(query=dict(redirects=[{"from":"DUAD","to":"Test"}],
            pages={"1":page("Test", base + "| sc_release_date = June 14, 2025"),
                   "2":page("CORI", base)}))
        rows = list(yugipedia(["DUAD","CORI"], lambda _: r))
        self.assertEqual([(x["code"], x["day"]) for x in rows], [("DUAD","2025-06-14")])

    def test_priority_and_cache(self):
        from community import merge, row, OFFICIAL, DCG, POKE
        from releases import read_source
        official = row(1, "官方名称", "2026-01", "", "official", "BT-24")
        dcg = row(2, "时空异客", "2026-01-17", "", "dcg", "BT24")
        cached = read_source(lambda: [], dict(items=[dcg]))
        feeds = {OFFICIAL: dict(items=[official]), DCG: cached,
                 POKE: dict(items=[dict(dcg, day="2026-01-16")])}
        result, = merge(feeds)
        self.assertTrue(result["refs"][1]["cached"])
        self.assertTrue(result["conflict"])
        self.assertEqual(result["day"], "2026-01-17")
        official["day"] = "2026-01-18"
        self.assertEqual(merge(feeds)[0]["day"], "2026-01-18")
        official["day"] = "2026-02"
        self.assertEqual(merge(feeds)[0]["day"], "2026-02")


class ReleaseScopeTests(unittest.TestCase):
    def test_product_scope(self):
        from releases import release_type
        for game, kind, name, code, expected in [
            ("gundam_jp", "ブースター", "Blazing Fist", "GD07", "补充包"),
            ("gundam_sc", "预组", "客製牌組盒", "SC01", None),
            ("dgm_default", "限定商品", "限定卡包", "LM-06", "补充包"),
            ("dgm_sc", "其他", "礼盒", "PB-25", None),
            ("op_sc", "扩充包", "周年纪念套装", "PRC", None),
            ("ygo_ocg", "基本パック", "DUELIST ADVANCE", "DUAD", "数字盒"),
            ("ygo_sc", "简中商品", "决斗者升级", "DUAD", "数字盒"),
            ("ygo_sc", "系列补充包", "牌组构筑包", "DBGV", "扩展"),
            ("ygo_sc", "主题卡组", "预组牌组", "SD48", "构筑"),
            ("ygo_ocg", "スペシャルセット", "DUELIST BOX", "25DB", None),
            ("ygo_ocg", "预组", "豪华决斗套装", "DDS2", None),
        ]:
            with self.subTest(game=game, code=code):
                item = dict(kind=kind, name=name, code=code)
                self.assertEqual(release_type(game, item, {"DUAD": "数字盒"}), expected)

    def test_old_cache_and_failed_source(self):
        from community import row, OFFICIAL
        from releases import read_source
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            items = [row(1, "周边", "2027-01", "周边商品", "", ""),
                     row(2, "卡组", "2027-01", "基本卡组", "", "ST-27")]
            file = path / "official-releases.json"
            file.write_text(json.dumps({"dgm_sc": {"items": items}}))
            c = Calendar(path, path)
            c.save()
            result = json.loads(file.read_text("utf8"))["dgm_sc"]
            self.assertEqual([x["type"] for x in result["items"]], ["构筑"])
            fallback = read_source(lambda: [], result["feeds"][OFFICIAL])
            self.assertEqual([x["code"] for x in fallback["items"]], ["ST-27"])
