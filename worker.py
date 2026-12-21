"""Run only trusted ERP functions in a short-lived process."""

import json
import sys
from pathlib import Path


def run(erp, job, log):
    sys.path.insert(0, str(erp))
    from gjp_updater.__main__ import load_client
    from gjp_updater.outbound import reconcile, payload, submit

    client = load_client(erp / "config.json", 25)
    for name, title in [
        ("query_categories", "查询商品分类"),
        ("query_products", "查询商品"),
    ]:

        def traced(*args, fn=getattr(client, name), text=title, **kwargs):
            params = args[0] if args else {}
            label = "批量回查商品" if "ptypeIds" in params else text
            result = fn(*args, **kwargs)
            rows = result["data"]
            count = len(rows if isinstance(rows, list) else rows["list"])
            log(f"{label} · 返回 {count} 条")
            return result

        setattr(client, name, traced)
    result = reconcile(client, job["snapshot"])
    log(f"商品匹配 {result['stats']['matched']} / {result['stats']['lines']}")
    bills = []
    receipts = erp / "outputs/order-receipts"
    for b in result["orders"]:
        receipt = receipts / ("JHS" + b["reference"] + ".json")
        if receipt.exists():
            b["blocked"].append("已有提交记录")
        if job["mode"] == "simulate" and b["blocked"] == ["status or refund"]:
            b["blocked"] = []
            b["test_only"] = True
        if not b["blocked"]:
            body = payload(
                b,
                job["warehouse"] or "模拟仓库",
                job["customer"] or "模拟客户",
                job["mode"] == "simulate",
            )
            bills.append(body)
    if job["mode"] == "execute":
        if (
            not job["warehouse"]
            or not job["customer"]
            or not bills
            or bills != job["confirmed"]
        ):
            raise ValueError("预览已变化，请重新核对")
        for body in bills:
            submit(client, body, receipts)
            log("已提交销售出库单 " + body["number"])
    # Never round large ERP identifiers in browser JavaScript.
    return dict(result=result, bills=bills)


if __name__ == "__main__":
    job = json.load(sys.stdin)
    try:
        out = run(
            Path(sys.argv[1]),
            job,
            lambda msg: print(json.dumps(dict(log=msg)), flush=True),
        )
        print(json.dumps(dict(output=out)), flush=True)
    except Exception as exc:
        print(json.dumps(dict(error=type(exc).__name__)), flush=True)
        sys.exit(1)
