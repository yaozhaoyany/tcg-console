import React, { useState, useEffect } from "react";
import {
  Button,
  Drawer,
  Input,
  Checkbox,
  Empty,
  App,
  Segmented,
  Select,
  Spin,
} from "antd";
import {
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  SlidersHorizontal,
  Search,
  Copy,
  CalendarDays,
} from "lucide-react";
import { timeline, type Category } from "./releaseGroups";
import "./calendar.css";

type Pack = {
  id: string;
  day: string;
  code: string;
  name: string;
  kind: string;
  type: Category;
  url: string;
  source?: string;
  conflict?: boolean;
  refs?: { source: string; day: string; url: string; cached: boolean }[];
};
type Game = {
  id: string;
  name: string;
  source?: string;
  updated?: string;
  error?: string;
  items?: Pack[];
};
type Data = { games: Game[]; progress: number | null };
const pad = (n: number) => String(n).padStart(2, "0");
const iso = (d: Date) =>
  [d.getFullYear(), pad(d.getMonth() + 1), pad(d.getDate())].join("-");
const pref = "tcg-official-games";
const colors = [
  "#137a68",
  "#4261bb",
  "#9752a6",
  "#bd5a2b",
  "#19759b",
  "#825731",
  "#ae4474",
];
const tone = (g: Game) =>
  colors[
    Array.from(g.id).reduce(
      (h, c) => (h * 31 + c.charCodeAt(0)) % colors.length,
      0,
    )
  ];
export default function Releases({ token }: { token: string }) {
  const { message } = App.useApp();
  const today = iso(new Date());
  const [month, setMonth] = useState(today.slice(0, 7)),
    [data, set] = useState<Data>(),
    [error, fail] = useState(""),
    [filter, show] = useState(false),
    [q, search] = useState(""),
    [term, find] = useState(""),
    [view, mode] = useState("发售时间轴"),
    [period, setPeriod] = useState("近期"),
    [pendingOnly, setPending] = useState(false),
    [details, inspect] = useState<string[]>([]),
    [day, pick] = useState(""),
    [busy, wait] = useState(false);
  const [selected, select] = useState<string[] | null>(() =>
    JSON.parse(localStorage.getItem(pref) || "null"),
  );
  function choose(ids: string[] | null) {
    select(ids);
    localStorage.setItem(pref, JSON.stringify(ids));
  }
  async function load() {
    const r = await fetch("/api/calendar");
    if (!r.ok) throw Error();
    const d: Data = await r.json();
    set(d);
    fail("");
    return d;
  }
  async function refresh() {
    wait(true);
    try {
      const r = await fetch("/api/calendar/refresh", {
        method: "POST",
        headers: { "x-console": token },
      });
      if (!r.ok) throw Error();
      await load();
    } catch {
      fail("更新失败，请刷新页面后重试");
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    let active = true;
    load()
      .then((d) => {
        if (
          active &&
          d.progress === null &&
          d.games.every((g) => !g.updated || g.updated.slice(0, 10) < today)
        )
          refresh();
      })
      .catch(() => fail("无法读取日历，请检查本地服务"));
    return () => {
      active = false;
    };
  }, [today]);
  useEffect(() => {
    if (data?.progress == null) return;
    const t = setTimeout(
      () => load().catch(() => fail("同步状态读取失败，请刷新页面")),
      900,
    );
    return () => clearTimeout(t);
  }, [data]);
  if (!data)
    return error ? (
      <Button onClick={() => location.reload()}>{error}</Button>
    ) : (
      <Spin />
    );
  const { games, progress } = data,
    active = games.filter((g) => !selected || selected.includes(g.id));
  const results = games.filter((g) =>
    (g.name + g.id).toLowerCase().includes(term.trim().toLowerCase()),
  );
  const rows = active
    .flatMap((g) => (g.items || []).map((p) => ({ ...p, g })))
    .filter(p => !pendingOnly || p.day.length === 7)
    .filter((p) =>
      (p.g.name + " " + p.code + " " + p.name + " " + p.kind + " " + p.type)
        .toLowerCase()
        .includes(q.trim().toLowerCase()),
    )
    .sort((a, b) => (a.day || "9999").localeCompare(b.day || "9999"));
  const current = rows.filter((p) => p.day.startsWith(month)),
    future = rows.filter(
      (p) =>
        !p.day || p.day >= (p.day.length === 7 ? today.slice(0, 7) : today),
    );
  const [y, m] = month.split("-").map(Number),
    offset = (new Date(y, m - 1, 1).getDay() + 6) % 7;
  function move(by: number) {
    setMonth(iso(new Date(y, m - 1 + by, 1)).slice(0, 7));
  }
  const cells = Array.from(
    { length: 7 * Math.ceil((offset + new Date(y, m, 0).getDate()) / 7) },
    (_, i) => iso(new Date(y, m - 1, i + 1 - offset)),
  );
  function list(items: typeof rows) {
    return items.length ? (
      items.map((p) => (
        <div className="releaseRow" key={p.g.id + p.id}>
          <div>
            <b style={{ color: tone(p.g) }}>{p.g.name}</b>　
            {p.day || "日期待定"}
            {p.day.length === 7 ? " · 日待定" : ""}
            {" · "}{p.source || "官网"}
            {p.conflict && <b className="relwarning"> · 日期冲突</b>}
          </div>
          <strong>
            {p.code} {p.name}
          </strong>
          <div>
            {p.type}{p.kind && p.type !== p.kind && " · " + p.kind}
            {p.code && (
              <Button
                type="link"
                size="small"
                icon={<Copy size={13} />}
                onClick={async () => {
                  await navigator.clipboard.writeText(p.code);
                  message.success("已复制编号");
                }}
              >
                复制编号
              </Button>
            )}
          </div>
          <div className="relbar">
            {(p.refs || [{source: "官网", day: p.day, url: p.url, cached: !!p.g.error}]).map((ref) => (
              <a key={ref.source} href={ref.url} target="_blank" rel="noreferrer">
                {ref.source} {ref.day}{ref.cached && "（缓存）"} ↗
              </a>
            ))}
          </div>
        </div>
      ))
    ) : (
      <Empty
        image={Empty.PRESENTED_IMAGE_SIMPLE}
        description="所选范围内暂无发售记录"
      />
    );
  }
  const years = [...new Set(games.flatMap(g => (g.items || []).map(p => p.day.slice(0,4))))].sort();
  const currentYear = today.slice(0,4);
  const history = years.filter(y => y < currentYear).reverse();
  const schedule = timeline(period === "近期" ? future : rows.filter(p => p.day.startsWith(period)));
  function cards(groups: (typeof rows)[]) {
    return groups.map(group => {
      const p = group.find(x => x.g.name.endsWith("简中")) || group[0];
      const name = p.name.replace(/^(数码宝贝卡牌对战|デジモンカードゲーム|游戏王 公式卡片游戏 决斗怪兽|航海王卡牌对战)\s*/, "")
        .replace(/（简体中文版）$/, "").trim();
      return (
        <button className="releaseCard" key={p.g.id + p.id}
          onClick={() => inspect(group.map(x => x.g.id + ":" + x.id))}>
          <div className="releaseMeta">
            <span data-kind={p.type}>{p.type}</span>
            <b style={{color: tone(p.g)}}>{p.g.name.replace(/ (简中|日文)$/, "")}</b>
            {p.code && <code>{p.code}</code>}
            <ChevronRight size={15} />
          </div>
          <strong>{name || p.name}</strong>
          <div className="releaseDates">
            {group.map(x => (
              <span key={x.g.id} className={x.day.length === 7 ? "pendingDate" : ""}>
                {x.g.name.split(" ").at(-1)}
                <b>{x.day.length === 7 ? Number(x.day.slice(5)) + " 月 · 日期待定"
                  : x.day.slice(5).replace("-", "/")}</b>
                {x.conflict ? <em>⚠ 日期冲突</em> : x.source && x.source !== "官网" ? "◇ " + x.source : "官网"}
              </span>
            ))}
          </div>
        </button>
      );
    });
  }
  function renderTimeline() {
    if (!schedule.length) return <Empty description="所选范围内暂无发售记录" />;
    return schedule.map(([ym, groups]) => {
      const pending = groups.flat().filter(x => x.day.length === 7).length;
      return (
        <section className="releaseMonth" key={ym}>
          <h2>
            <time dateTime={ym}>
              {ym.slice(0, 4)} 年 <b>{Number(ym.slice(5))} 月</b>
            </time>
            <small>{groups.length} 款</small>
            {!!pending && <span>{pending} 个版本日期待定</span>}
          </h2>
          <div className="releaseCards">{cards(groups)}</div>
        </section>
      );
    });
  }
  const errors = games.filter((g) => g.error).length;
  const stamp = games
    .map((g) => g.updated || "")
    .sort()
    .at(-1);
  return (
    <div className="rel">
      <div className="relbar">
        <div>
          <h1>发售日历</h1>
          <p>
            官网与社区发售情报 ·{" "}
            {stamp
              ? stamp.replace("T", " ").slice(0, 16) + " 更新"
              : "等待同步"}
            　{games.filter((g) => g.updated && !g.error).length}/{games.length}{" "}
            个采集品类已同步
          </p>
        </div>
        <Button
          type="primary"
          icon={<RefreshCw size={15} />}
          loading={busy || progress !== null}
          onClick={refresh}
        >
          {progress !== null
            ? "同步中 " + progress + "/" + games.length
            : "更新发售数据"}
        </Button>
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="relbox">
        <div className="relbar">
          {view === "月历" ? (
            <>
              <Button
                aria-label="上个月"
                icon={<ChevronLeft size={16} />}
                onClick={() => move(-1)}
              />
              <input
                aria-label="选择月份"
                type="month"
                value={month}
                min="1990-01"
                max="2100-12"
                onChange={(e) => {
                  if (e.target.value && e.target.validity.valid)
                    setMonth(e.target.value);
                }}
              />
              <Button
                aria-label="下个月"
                icon={<ChevronRight size={16} />}
                onClick={() => move(1)}
              />
              <Button onClick={() => setMonth(today.slice(0, 7))}>本月</Button>
            </>
          ) : view === "发售时间轴" ? (
            <div className="periodButtons">
              {["近期", ...years.filter(y => y >= currentYear)].map(value => (
                <button key={value} aria-pressed={period === value}
                  onClick={() => setPeriod(value)}>{value}</button>
              ))}
              {!!history.length && <Select aria-label="历史年份" variant="borderless"
                placeholder="往年" value={history.includes(period) ? period : undefined}
                options={history.map(value => ({value, label: value}))} onChange={setPeriod} />}
            </div>
          ) : <b>从今天起</b>}
          <span className="relcount">
            {view === "发售时间轴" ? schedule.reduce((n, [, groups]) => n + groups.length, 0) + " 款"
              : (view === "月历" ? current.length : future.length) + " 个版本"}
          </span>
          <div className="grow" />
          <Segmented
            options={["发售时间轴", "月历", "即将发售"]}
            value={view}
            onChange={mode}
          />
        </div>
        <div className="relbar relfilters">
          <Button
            onClick={() => show(true)}
            icon={<SlidersHorizontal size={15} />}
          >
            {selected
              ? "已选 " + active.length + " 个品类"
              : "全部品类 (" + games.length + ")"}
          </Button>
          {active.length <= 4 &&
            active.map((g) => (
              <b key={g.id} style={{ color: tone(g) }}>
                {g.name}
              </b>
            ))}
          {errors > 0 && (
            <button
              className="relwarning"
              onClick={() => {
                find("");
                show(true);
              }}
            >
              {errors} 个品类有来源未更新
            </button>
          )}
          <Checkbox checked={pendingOnly} onChange={e => setPending(e.target.checked)}>
            仅看日期待定
          </Checkbox>
          <div className="grow" />
          <Input
            allowClear
            prefix={<Search size={15} />}
            style={{ width: 220 }}
            placeholder="搜索编号、名称或游戏"
            value={q}
            onChange={(e) => search(e.target.value)}
          />
        </div>
        {view === "月历" ? (
          <>
            <div className="relgrid">
              {Array.from("一二三四五六日").map((x) => (
                <div key={x} className="weekday">
                  周{x}
                </div>
              ))}
              {cells.map((d) => {
                const events = current.filter((p) => p.day === d);
                return (
                  <button
                    key={d}
                    disabled={!events.length}
                    className={[
                      "relday",
                      d === today ? "today" : "",
                      d.startsWith(month) ? "" : "muted",
                    ].join(" ")}
                    onClick={() => pick(d)}
                    aria-label={d + " " + events.length + "款"}
                  >
                    <div>
                      <b>{Number(d.slice(-2))}</b>
                      {events.length > 0 && <small>{events.length} 款</small>}
                    </div>
                    {events.slice(0, 2).map((p) => (
                      <span
                        key={p.g.id + p.id}
                        style={{
                          color: tone(p.g),
                          background: tone(p.g) + "10",
                        }}
                        title={p.g.name + " " + p.code + " " + p.name}
                      >
                        {p.conflict ? "⚠ " : p.source && p.source !== "官网" ? "◇ " : ""}
                        {p.g.name} · {p.code || p.name}
                      </span>
                    ))}
                    {events.length > 2 && <em>+ {events.length - 2} 款</em>}
                  </button>
                );
              })}
            </div>
            {current.some((p) => p.day === month) &&
              list(current.filter((p) => p.day === month))}
          </>
        ) : view === "即将发售" && list(future)}
      </div>
      {view === "发售时间轴" && renderTimeline()}
      <p>
        ◇ 社区补充　⚠ 日期冲突，优先显示官网日期。点击商品或月历日期可核对各来源。近期包含今天起的商品和本月日期待定的商品。
      </p>
      <Drawer
        title="筛选游戏与语言"
        width={450}
        open={filter}
        onClose={() => show(false)}
        footer={
          <Button block type="primary" onClick={() => show(false)}>
            查看所选品类（{active.length}）
          </Button>
        }
      >
        <Input
          allowClear
          placeholder="搜索游戏、语言或代码"
          value={term}
          onChange={(e) => find(e.target.value)}
        />
        <div className="relbar">
          <Button type="link" onClick={() => choose(null)}>
            全选
          </Button>
          <Button type="link" onClick={() => choose([])}>
            清空
          </Button>
        </div>
        {results.map((g) => (
          <div className="relcheck" key={g.id}>
            <Checkbox
              checked={active.includes(g)}
              onChange={(e) =>
                choose(
                  e.target.checked
                    ? [...active.map((a) => a.id), g.id]
                    : active.filter((a) => a !== g).map((a) => a.id),
                )
              }
            >
              {g.name}
            </Checkbox>
            {g.source && (
              <a href={g.source} target="_blank" rel="noreferrer">
                官网 ↗
              </a>
            )}
            <small style={{ color: g.error ? "#af5715" : "#728090" }}>
              {g.error
                ? g.error + " · 未更新"
                : !g.updated
                  ? "待同步"
                  : "已同步"}
            </small>
          </div>
        ))}
      </Drawer>
      <Drawer title="商品与发售来源" open={details.length > 0}
        onClose={() => inspect([])} width={490}>
        {list(rows.filter(x => details.includes(x.g.id + ":" + x.id)))}
      </Drawer>
      <Drawer
        open={!!day}
        onClose={() => pick("")}
        title={
          <div className="relbar">
            <CalendarDays size={18} />
            {day} 发售商品
          </div>
        }
        width={470}
      >
        {list(current.filter((p) => p.day === day))}
      </Drawer>
    </div>
  );
}
