from releases import install
import asyncio, json, sys, secrets, threading, webbrowser, subprocess, os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


cfg = read(ROOT / "config.json")
prefs = ROOT / "config.local.json"
if prefs.exists():
    cfg.update(read(prefs))
jh = (ROOT / cfg["collector"]).resolve()
erp = (ROOT / cfg["erp"]).resolve()
entry = jh / "scripts/run-order-export.mjs"
local = ROOT / "local"
local.mkdir(exist_ok=True)
history = local / "history.jsonl"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)
token = secrets.token_hex(24)
busy = ""
preview = None
logs = []
if history.exists():
    for line in history.read_text(encoding="utf8").splitlines()[-500:]:
        try:
            logs.append(json.loads(line))
        except ValueError:
            pass


def now():
    return datetime.now(timezone(timedelta(hours=8)))


def log(msg, level="info"):
    item = dict(time=now().strftime("%Y-%m-%d %H:%M:%S"), msg=msg, level=level)
    logs.append(item)
    with history.open("a", encoding="utf8") as fp:
        fp.write(json.dumps(item) + "\n")


def snapshots():
    paths = [
        p
        for kind in ("daily", "all")
        for p in (jh / "outputs/orders" / kind).glob("*.json")
        if p.is_file()
    ]
    return {
        p.parent.name + "/" + p.name: p
        for p in sorted(paths, key=lambda p: p.stat().st_mtime, reverse=True)
    }


def snapshot(key):
    path = snapshots().get(key)
    if not path:
        raise HTTPException(404, "请先采集订单")
    try:
        data = read(path)
        if not data.get("complete") or len(data["orders"]) != data["expected_total"]:
            raise ValueError()
        return data
    except (KeyError, ValueError, OSError, TypeError):
        raise HTTPException(409, "订单文件不完整，请重新采集")


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method == "POST" and request.headers.get("x-console") != token:
        return JSONResponse({"detail": "请刷新控制台"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/api/state")
async def state(key: str = ""):
    files = snapshots()
    key = key or next(iter(files), "")
    data = snapshot(key) if key else {}
    receipts = {}
    for order in data.get("orders", []):
        ref = order["order_uuid"]
        if not ref.isdigit():
            continue
        path = erp / "outputs/order-receipts" / ("JHS" + ref + ".json")
        if path.exists():
            try:
                r = read(path)
                receipts[ref] = (
                    "已提交"
                    if r.get("state") == "saved" and not r.get("draft")
                    else "待核对"
                )
            except ValueError:
                receipts[ref] = "待核对"
    return dict(
        key=key,
        files=list(files),
        data=data,
        receipts=receipts,
        busy=busy,
        token=token,
        settings={k: cfg[k] for k in ["warehouse", "customer"]},
        collector=entry.exists(),
        erp=(erp / "gjp_updater/outbound.py").exists()
        and (erp / "config.json").exists(),
        preview=preview["display"] if preview and preview["key"] == key else None,
        logs=logs[-500:],
    )


@app.get("/api/events")
async def events():
    async def stream():
        last = None
        while True:
            marker = (len(logs), busy)
            if marker != last:
                yield "data: " + json.dumps(marker) + "\n\n"
                last = marker
            else:
                yield ": keepalive\n\n"
            await asyncio.sleep(0.6)

    return StreamingResponse(stream(), media_type="text/event-stream")


class Settings(BaseModel):
    warehouse: str = Field(max_length=100)
    customer: str = Field(max_length=100)


@app.post("/api/settings")
async def settings(s: Settings):
    global preview
    if busy:
        raise HTTPException(409, "任务正在运行")
    values = {k: v.strip() for k, v in s.model_dump().items()}
    prefs.write_text(json.dumps(values, ensure_ascii=False), encoding="utf8")
    cfg.update(values)
    preview = None
    log("出库设置已保存", "ok")


class Job(BaseModel):
    mode: Literal["collect", "simulate", "preview", "execute"]
    key: str = ""
    confirmation: str = ""


titles = {
    "collect": "采集今日订单",
    "simulate": "模拟出库",
    "preview": "正式出库预览",
    "execute": "提交出库",
}
flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


async def collect():
    if not entry.exists():
        raise ValueError("找不到订单采集脚本")
    if (jh / "runs/collect-auto.lock").exists():
        pid = int((jh / "runs/collect-auto.lock").read_text().strip())
        # Check via Node on Windows. Python os.kill(pid, 0) can terminate a process.
        check = await asyncio.create_subprocess_exec(
            "node",
            "-e",
            'try{process.kill(Number(process.argv[1]),0)}catch(e){process.exit(e.code==="ESRCH"?1:0)}',
            str(pid),
            creationflags=flags,
        )
        if await check.wait() != 1:
            raise ValueError("已有采集任务运行，请稍后再试")
    before = set(snapshots())
    proc = await asyncio.create_subprocess_exec(
        "node", str(entry), cwd=jh, stdout=-1, stderr=-2, creationflags=flags
    )
    messages = {
        "runtime-detected": "检测到微信小程序环境",
        "offsets-detected": "运行环境适配完成",
        "runtime-ready": "正在打开集换社",
        "miniapp-connected": "集换社已连接",
        "Miniapp ready": "开始读取订单列表和明细",
        "Still waiting": "等待小程序连接",
        "Order output:": "订单文件已生成",
        "update check unavailable": "更新检查不可用，使用本地依赖",
    }
    async for raw in proc.stdout:
        line = raw.decode(errors="replace")
        for k, v in messages.items():
            if k in line:
                log(v, "warn" if "unavailable" in k else "info")
                break
    if await proc.wait():
        raise ValueError("采集失败，请检查微信登录状态和采集器日志")
    key = next(
        (k for k in snapshots() if k.startswith("daily/") and k not in before), None
    )
    if not key:
        raise ValueError("未找到新的日报")
    log(f"采集完成 · {len(snapshot(key)['orders'])} 笔订单", "ok")


async def run(job, data, confirmed):
    global preview, busy
    try:
        log(titles[job.mode] + " · 开始")
        if job.mode == "collect":
            await collect()
            return
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            "-B",
            str(ROOT / "worker.py"),
            str(erp),
            stdin=-1,
            stdout=-1,
            stderr=asyncio.subprocess.DEVNULL,
            limit=64 * 1024 * 1024,
            creationflags=flags,
        )
        proc.stdin.write(
            json.dumps(
                dict(
                    mode=job.mode,
                    snapshot=data,
                    confirmed=confirmed,
                    warehouse=cfg["warehouse"],
                    customer=cfg["customer"],
                )
            ).encode()
        )
        await proc.stdin.drain()
        proc.stdin.close()
        out = None
        async for raw in proc.stdout:
            event = json.loads(raw)
            if "log" in event:
                log(event["log"])
            if "output" in event:
                out = event["output"]
        if await proc.wait() or out is None:
            raise ValueError(
                "提交未完成，请先核查管家婆及提交记录"
                if confirmed
                else "核验失败，请检查管家婆配置、网络和订单文件"
            )
        count = len(out["bills"])
        if job.mode == "execute":
            log(f"已提交 {count} 张销售出库单，请在管家婆核对审核状态", "ok")
        else:
            preview = dict(
                key=job.key,
                data=data,
                bills=out["bills"],
                display=dict(
                    mode=job.mode,
                    id=secrets.token_hex(16),
                    count=count,
                    result=out["result"],
                ),
            )
            log(
                f"{titles[job.mode]}完成 · {count} 笔可制单，{len(data['orders']) - count} 笔跳过，未写入管家婆",
                "ok",
            )
    except Exception as e:
        log(
            str(e)
            if type(e) == ValueError
            else "任务异常，请检查依赖和日志 · " + type(e).__name__,
            "error",
        )
    finally:
        busy = ""


task = None


@app.post("/api/run")
async def start(j: Job):
    global task, busy, preview
    if busy:
        raise HTTPException(409, "已有任务运行中")
    data = snapshot(j.key) if j.mode != "collect" else None
    confirmed = []
    if j.mode in ("preview", "execute") and not (cfg["warehouse"] and cfg["customer"]):
        raise HTTPException(409, "请先设置仓库和客户")
    if j.mode == "execute":
        if not (
            preview
            and preview["display"]["mode"] == "preview"
            and j.confirmation == preview["display"]["id"]
            and preview["key"] == j.key
            and preview["data"] == data
            and preview["bills"]
        ):
            raise HTTPException(409, "正式预览已失效，请重新核对")
        confirmed = preview["bills"]
    preview = None
    busy = j.mode
    task = asyncio.create_task(run(j, data, confirmed))
    return {"started": True}


install(app,jh,local)
app.mount("/", StaticFiles(directory=ROOT / "dist", html=True), name="web")
if __name__ == "__main__":
    import uvicorn

    if "--open" in sys.argv:
        threading.Timer(1.2, webbrowser.open, args=["http://127.0.0.1:8010"]).start()
    uvicorn.run(app, host="127.0.0.1", port=8010, access_log=False)
