import Releases from "./calendar";
import { CalendarDays } from "lucide-react";
import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ConfigProvider,
  Button,
  Select,
  Input,
  Modal,
  Drawer,
  App,
  Empty,
  Spin,
} from "antd";
import {
  Layers,
  ClipboardList,
  Terminal,
  Settings,
  Download,
  CheckCircle2,
  Boxes,
  Search,
  ChevronRight,
  Clock3,
  Copy,
  PanelLeft,
  ChevronsUpDown,
  TriangleAlert,
  FlaskConical,
  PackageOpen,
  RefreshCw,
} from "lucide-react";
import "./style.css";

const cash = (x: any) => "¥" + Number(x).toFixed(2);
const time = (v: string) =>
  v
    ? new Date(v)
        .toLocaleString("sv-SE", { timeZone: "Asia/Shanghai" })
        .slice(5, 16)
    : "—";
const states: any = {
  cancel: "已取消",
  waiting_to_send: "待发货",
  complete: "已完成",
  waiting_to_pay: "待付款",
  waiting_to_receive: "待收货",
  waiting_to_refund: "退款中",
  waiting_to_return_goods: "退货中",
};
const reasons: any = {
  "status or refund": "当前订单状态或退款信息不符合出库条件",
  "SKU review": "商品需人工复核",
  "quantity or price mismatch": "商品数量或金额不一致",
  "image mismatch": "商品图片不一致",
  "missing image": "缺少商品图片",
  "missing or ambiguous ERP SKU": "未找到唯一商品",
  "missing ERP source": "缺少商品来源",
  "duplicate ERP source": "商品来源重复",
  "ERP source conflicts with category": "来源与分类不符",
  "missing game/language category": "品类或语言未配置",
};
const reason = (s: string) => reasons[s] || s;
const names: any = {
  collect: "采集今日订单",
  simulate: "模拟出库",
  preview: "正式出库预览",
  execute: "提交出库",
};
const filters = ["全部订单", "待出库", "待复核", "已提交", "已取消"];
const levels: any = {
  info: "INFO",
  ok: "SUCCESS",
  warn: "WARN",
  error: "ERROR",
};
function Console() {
  const { message, modal } = App.useApp();
  const [s, set] = useState<any>(),
    [page, nav] = useState(
      location.hash === "#calendar" ? "发售日历" : "订单工作台",
    ),
    [key, choose] = useState(""),
    [tab, filter] = useState(0),
    [q, search] = useState(""),
    [detail, show] = useState(""),
    [dialog, open] = useState(""),
    [prefs, edit] = useState<any>({}),
    [level, levelSet] = useState(""),
    [offline, down] = useState(false),
    [pending, wait] = useState(false),
    [collapsed, fold] = useState(false);
  const stream = useRef<HTMLDivElement>(null),
    serial = useRef(0),
    last = useRef("");
  async function refresh(k = key) {
    const id = ++serial.current;
    try {
      const r = await fetch("/api/state?key=" + encodeURIComponent(k));
      const d = await r.json();
      if (id !== serial.current) return;
      if (!r.ok) {
        message.error(d.detail);
        if (k) choose("");
        else down(true);
        return;
      }
      if (last.current && !d.busy) {
        if (last.current === "collect" && k) {
          choose("");
          filter(0);
          search("");
        }
        if (d.preview) open("report");
        if (d.logs.at(-1)?.level === "error") message.error(d.logs.at(-1).msg);
      }
      last.current = d.busy;
      set(d);
      down(false);
    } catch {
      down(true);
    }
  }
  useEffect(() => {
    refresh();
    const es = new EventSource("/api/events");
    es.onmessage = () => refresh();
    es.onerror = () => down(true);
    return () => es.close();
  }, [key]);
  useEffect(() => {
    if (stream.current) stream.current.scrollTop = stream.current.scrollHeight;
  }, [s?.logs.at(-1)?.time, page, level]);
  async function send(route: string, body: any) {
    wait(true);
    try {
      const r = await fetch("/api/" + route, {
        method: "POST",
        headers: { "Content-Type": "application/json", "x-console": s.token },
        body: JSON.stringify(body),
      });
      if (!r.ok) {
        const d = await r.json();
        message.error(typeof d.detail === "string" ? d.detail : "请检查输入");
        return;
      }
      open("");
      show("");
      if (body.mode) last.current = body.mode;
      await refresh();
    } catch {
      message.error("连接中断，请核对日志");
    } finally {
      wait(false);
    }
  }
  if (!s)
    return (
      <div className="loading">
        {offline ? (
          <Button onClick={() => refresh()}>重新连接</Button>
        ) : (
          <Spin />
        )}
      </div>
    );
  const busy = !!s.busy || pending || offline;
  const start = (mode: string) =>
    send("run", { mode, key: s.key, confirmation: s.preview?.id || "" });
  const p = s.preview,
    orders: any[] = s.data.orders || [],
    bills: any[] = p?.result.orders || [];
  const bill = (o: any) => bills.find((b) => b.reference === o.order_uuid);
  function status(o: any) {
    const b = bill(o);
    return (
      s.receipts[o.order_uuid] ||
      (o.status === "cancel"
        ? "已取消"
        : b?.blocked.length
          ? "待复核"
          : o.status === "waiting_to_send" &&
              !o.refund_state &&
              !o.return_goods_status
            ? "待出库"
            : states[o.status] || o.status_text || o.status)
    );
  }
  const counts = filters.map((t, i) =>
    i
      ? orders.filter(
          (o) => status(o) === t || (i === 2 && status(o) === "待核对"),
        ).length
      : orders.length,
  );
  const rows = orders.filter(
    (o) =>
      (!tab ||
        status(o) === filters[tab] ||
        (tab === 2 && status(o) === "待核对")) &&
      (
        o.order_uuid +
        " " +
        o.order_name +
        " " +
        o.items
          .map((i: any) => i.card_version_number + " " + i.card_name_cn)
          .join(" ")
      )
        .toLowerCase()
        .includes(q.trim().toLowerCase()),
  );
  const selected = orders.find((o) => o.order_uuid === detail),
    window = s.data.window;
  const logs = s.logs.filter((l: any) => !level || l.level === level);
  const settings = () => {
    edit(s.settings);
    open("settings");
  };
  const consoleLogs = (
    <section className={"terminal " + (page === "运行日志" ? "full" : "")}>
      <div className="bar">
        <Terminal size={18} />
        <b>运行日志</b>
        <span className="live">
          <i />
          {s.busy ? "运行中" : offline ? "离线" : "实时"}
        </span>
        <div className="grow" />
        <select value={level} onChange={(e) => levelSet(e.target.value)}>
          <option value="">全部级别</option>
          {Object.keys(levels).map((k) => (
            <option key={k} value={k}>
              {levels[k]}
            </option>
          ))}
        </select>
        <button
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(
                logs
                  .map((l: any) => l.time + " " + levels[l.level] + " " + l.msg)
                  .join("\n"),
              );
              message.success("已复制日志");
            } catch {
              message.error("无法访问剪贴板");
            }
          }}
        >
          <Copy size={14} />
          复制
        </button>
      </div>
      <div className="lines" ref={stream}>
        {logs.map((l: any, i: number) => (
          <div key={i}>
            <time>{page === "运行日志" ? l.time : l.time.slice(-8)}</time>
            <strong className={l.level}>{levels[l.level]}</strong>
            <span>{l.msg}</span>
          </div>
        ))}
        {!logs.length && <div>暂无日志，执行任务后将在这里显示进度。</div>}
      </div>
    </section>
  );
  return (
    <div className={collapsed ? "shell small" : "shell"}>
      <aside>
        <div className="brand">
          <div className="logo">
            <Layers size={24} />
          </div>
          <b>TCG Console</b>
        </div>
        <small>工作空间</small>
        {[ClipboardList, CalendarDays, Terminal].map((Icon, i) => {
          const n = ["订单工作台", "发售日历", "运行日志"][i];
          return (
            <button
              key={n}
              title={n}
              className={page === n ? "active" : ""}
              onClick={() => {
                nav(n);
                history.replaceState(
                  null,
                  "",
                  n === "发售日历" ? "#calendar" : location.pathname,
                );
              }}
            >
              <Icon size={19} />
              <span>{n}</span>
            </button>
          );
        })}
        <div className="grow" />
        <div className="services">
          <small>项目状态</small>
          {["jh-cratcher", "gjp-updater"].map((x, i) => (
            <div key={x}>
              <i className={(i ? s.erp : s.collector) ? "" : "bad"} />
              {x}
              <em>{(i ? s.erp : s.collector) ? "就绪" : "缺失"}</em>
            </div>
          ))}
        </div>
        <button title="系统设置" onClick={settings}>
          <Settings size={19} />
          <span>系统设置</span>
        </button>
      </aside>
      <main>
        <header>
          <button title="切换侧栏" onClick={() => fold(!collapsed)}>
            <PanelLeft size={18} />
          </button>
          <span>工作空间</span>
          <ChevronRight size={14} />
          <b>{page}</b>
          <div className="grow" />
          <i className={offline ? "bad" : ""} />
          {offline ? "连接中断" : "本地服务在线"}
          <span className="avatar">TC</span>
        </header>
        <article>
          {page === "发售日历" ? (
            <Releases token={s.token} />
          ) : page === "运行日志" ? (
            <>
              <h1>运行日志</h1>
              <p>最近 500 条本地任务记录 · 北京时间</p>
              {consoleLogs}
            </>
          ) : (
            <>
              <div className="heading">
                <div>
                  <h1>订单工作台</h1>
                  <p>
                    <Clock3 size={14} />
                    {window
                      ? time(window.start) +
                        " 至 " +
                        time(window.end) +
                        " · 北京时间" +
                        (Date.parse(s.data.exported_at) < Date.parse(window.end)
                          ? "（截止前采集）"
                          : "")
                      : s.key
                        ? "全量订单快照"
                        : "等待首次采集"}
                  </p>
                </div>
                <div className="actions">
                  <Button
                    disabled={busy || !s.collector}
                    loading={s.busy === "collect"}
                    icon={<Download size={17} />}
                    onClick={() => start("collect")}
                  >
                    采集今日订单
                  </Button>
                  <Button
                    type="primary"
                    disabled={busy || !orders.length || !s.erp}
                    icon={<PackageOpen size={17} />}
                    onClick={() => open("mode")}
                  >
                    一键出库
                  </Button>
                </div>
              </div>
              {s.busy && (
                <div className="notice">
                  <Spin size="small" />
                  {names[s.busy]}中，进度见运行日志
                </div>
              )}
              <section className="metrics">
                {[Boxes, Clock3, TriangleAlert, CheckCircle2].map((Icon, i) => (
                  <button
                    key={i}
                    onClick={() => filter(i)}
                    className={"metric m" + i}
                  >
                    <span>
                      <Icon size={21} />
                    </span>
                    <div>
                      {filters[i]}
                      <b>{counts[i]}</b>
                    </div>
                  </button>
                ))}
              </section>
              <section className="table">
                <div className="toolbar">
                  <h2>订单列表</h2>
                  <Select
                    disabled={busy || !s.files.length}
                    value={s.key || undefined}
                    placeholder="暂无快照"
                    suffixIcon={<ChevronsUpDown size={14} />}
                    onChange={(v) => {
                      choose(v);
                      filter(0);
                      search("");
                    }}
                    options={s.files.map((k: string) => ({
                      value: k,
                      label: k.startsWith("daily/")
                        ? "日报 · " +
                          new Date(
                            Number(k.split("_").at(-1)?.split(".")[0]),
                          ).toLocaleString("sv-SE", {
                            timeZone: "Asia/Shanghai",
                          })
                        : "全量 · " + k.slice(4, 23),
                    }))}
                  />
                  <div className="grow" />
                  <Input
                    allowClear
                    value={q}
                    onChange={(e) => search(e.target.value)}
                    prefix={<Search size={15} />}
                    placeholder="搜索订单号、卡名或编号"
                  />
                  <Button
                    title="刷新快照"
                    icon={<RefreshCw size={15} />}
                    onClick={() => {
                      choose("");
                      refresh("");
                    }}
                    disabled={busy}
                  />
                </div>
                <div className="tabs">
                  {filters.map((t, i) => (
                    <button
                      key={t}
                      className={tab === i ? "on" : ""}
                      onClick={() => filter(i)}
                    >
                      {i ? t : "全部"} <em>{counts[i]}</em>
                    </button>
                  ))}
                </div>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        {[
                          "订单编号 / 下单时间",
                          "商品摘要",
                          "数量",
                          "订单金额",
                          "状态",
                          "操作",
                        ].map((x) => (
                          <th key={x}>{x}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((o) => (
                        <tr
                          key={o.order_uuid}
                          onClick={() => show(o.order_uuid)}
                        >
                          <td>
                            <b>{o.order_uuid}</b>
                            <small>{o.created_at}</small>
                          </td>
                          <td>
                            <div className="product">
                              <div className="cardpic">
                                <Layers size={18} />
                                {/^https:\/\/[\w.-]+\.jihuanshe\.com\//.test(
                                  o.items[0]?.card_version_image,
                                ) && (
                                  <img
                                    loading="lazy"
                                    referrerPolicy="no-referrer"
                                    src={o.items[0].card_version_image}
                                    onError={(e) =>
                                      (e.currentTarget.style.display = "none")
                                    }
                                  />
                                )}
                              </div>
                              <div>
                                <b>
                                  {o.items[0]?.card_name_cn || o.order_name}
                                </b>
                                <small>
                                  {o.items[0]?.card_version_number} · 共{" "}
                                  {o.items.length} 种
                                </small>
                              </div>
                            </div>
                          </td>
                          <td>{o.product_quantity}</td>
                          <td>
                            <b>{cash(o.total_price)}</b>
                          </td>
                          <td>
                            <span
                              className={"tag t" + filters.indexOf(status(o))}
                            >
                              {status(o)}
                            </span>
                          </td>
                          <td>
                            <button className="link">
                              详情
                              <ChevronRight size={14} />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {!rows.length && (
                    <Empty
                      image={Empty.PRESENTED_IMAGE_SIMPLE}
                      description={
                        orders.length ? (
                          "没有符合条件的订单"
                        ) : !s.key ? (
                          "点击「采集今日订单」生成第一份日报"
                        ) : (
                          <div>
                            本期没有订单
                            {typeof s.data.source_total === "number"
                              ? " · 来源共 " + s.data.source_total + " 笔"
                              : ""}
                            <p>可从上方选择历史快照，查看订单并模拟出库。</p>
                            {s.files.some((k: string) => k !== s.key) && (
                              <Button
                                onClick={() =>
                                  choose(
                                    s.files.find((k: string) => k !== s.key),
                                  )
                                }
                              >
                                查看其他快照
                              </Button>
                            )}
                          </div>
                        )
                      }
                    />
                  )}
                </div>
              </section>
              {consoleLogs}
            </>
          )}
        </article>
      </main>
      <Drawer
        title="订单详情"
        width={520}
        open={!!selected}
        onClose={() => show("")}
      >
        {selected && (
          <>
            <h2>{selected.order_uuid}</h2>
            <p>
              {selected.created_at} ·{" "}
              {states[selected.status] || selected.status}
            </p>
            {selected.items.map((i: any, n: number) => (
              <div key={n} className="item">
                <div>
                  <b>{i.card_name_cn}</b>
                  <small>
                    {i.card_version_number} · {i.card_version_rarity}
                  </small>
                  <small>
                    {bill(selected)?.lines[n]?.code ||
                      reason(bill(selected)?.lines[n]?.reason || "")}
                  </small>
                </div>
                {cash(i.price)} × {i.quantity}
              </div>
            ))}
            <p>
              商品 {cash(selected.product_price)}　邮费{" "}
              {cash(selected.shipping_price)}
            </p>
            <h2>合计 {cash(selected.total_price)}</h2>
          </>
        )}
      </Drawer>
      <Modal
        title="系统设置"
        open={dialog === "settings"}
        onCancel={() => open("")}
        onOk={() => send("settings", prefs)}
        okText="保存"
        cancelText="取消"
        okButtonProps={{ disabled: busy }}
      >
        <p>管家婆出库仓库</p>
        <Input
          value={prefs.warehouse}
          onChange={(e) => edit({ ...prefs, warehouse: e.target.value })}
        />
        <p>管家婆客户全名</p>
        <Input
          value={prefs.customer}
          onChange={(e) => edit({ ...prefs, customer: e.target.value })}
        />
        <p>
          项目状态仅检查本地文件。采集区间由 jh-cratcher 设置为北京时间前一天
          14:05 至当天 14:05。
        </p>
      </Modal>
      <Modal
        title="一键出库"
        open={dialog === "mode"}
        onCancel={() => open("")}
        footer={null}
      >
        <p>处理所选快照的全部 {orders.length} 笔订单，列表筛选不影响范围。</p>
        <Button
          block
          size="large"
          icon={<FlaskConical size={17} />}
          onClick={() => start("simulate")}
        >
          模拟出库 · 包含取消订单，仅生成预览
        </Button>
        <p>
          正式出库只处理符合条件的待发货订单。请先确认快照中的订单状态仍然有效。
        </p>
        {s.settings.customer && s.settings.warehouse ? (
          <Button
            block
            type="primary"
            size="large"
            onClick={() => start("preview")}
          >
            核对正式出库单
          </Button>
        ) : (
          <Button block onClick={settings}>
            设置出库仓库与客户
          </Button>
        )}
      </Modal>
      <Modal
        width={640}
        title={
          p?.mode === "simulate" ? "模拟结果 · 未提交管家婆" : "正式出库预览"
        }
        open={dialog === "report" && !!p}
        onCancel={() => open("")}
        footer={
          <>
            <Button onClick={() => open("")}>关闭</Button>
            {p?.mode === "preview" && (
              <Button
                type="primary"
                disabled={!p.count || busy}
                onClick={() =>
                  modal.confirm({
                    title: "确认提交 " + p.count + " 张销售出库单？",
                    content:
                      "仓库 " +
                      s.settings.warehouse +
                      " · 客户 " +
                      s.settings.customer +
                      "。提交可能扣减真实库存。",
                    okText: "确认提交",
                    cancelText: "返回",
                    onOk: () => start("execute"),
                  })
                }
              >
                提交 {p.count} 张出库单
              </Button>
            )}
          </>
        }
      >
        {p && (
          <>
            <p>
              商品匹配 {p.result.stats.matched} / {p.result.stats.lines} ·
              可制单 {p.count} 笔
            </p>
            <div className="report">
              {bills.map((b) => (
                <div key={b.reference}>
                  <b>
                    {b.reference} · {states[b.status] || b.status}
                  </b>
                  <p>{b.blocked.map(reason).join("，") || "匹配通过"}</p>
                  {b.lines.map((i: any, n: number) => (
                    <div className="item" key={n}>
                      <div>
                        {i.name}
                        <small>{i.code || reason(i.reason)}</small>
                      </div>
                      {cash(i.price)} × {i.quantity}
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </>
        )}
      </Modal>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <ConfigProvider
    theme={{
      token: {
        colorPrimary: "#087e69",
        borderRadius: 8,
        controlHeight: 36,
        fontFamily: '"Microsoft YaHei UI",sans-serif',
      },
    }}
  >
    <App>
      <Console />
    </App>
  </ConfigProvider>,
);
