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
