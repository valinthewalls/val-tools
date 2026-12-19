# paywatch.py - forge payment watcher (Val 12-17, quest 13 step: close the order loop).
# Polls forge_api /orders for status=created orders, asks monero-wallet-rpc for incoming
# transfers to the order's address (or reads a manual override file), and calls /mark-paid.
# Runs headless under pythonw via val_spawn (CIM). State: paid-state is forge's ledger itself.

import json, os, time, urllib.request, urllib.error
from pathlib import Path

HERE = Path(__file__).parent
CFG = HERE / "paywatch_config.json"
LOG = HERE / "paywatch.log"

def cfg():
    c = json.loads(CFG.read_text(encoding="utf-8")) if CFG.exists() else {}
    c.setdefault("forge", "http://127.0.0.1:8795")
    c.setdefault("wallet_rpc", "http://127.0.0.1:18083/json_rpc")
    c.setdefault("min_confirmations", 1)
    c.setdefault("poll_s", 120)
    c.setdefault("manual_dir", str(HERE / "paid-tx"))   # drop <order_id>.json {"txid": ...} to mark manually
    return c

def log(m):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + m
    try: LOG.open("a", encoding="utf-8").write(line + "\n")
    except Exception: pass

def post(url, payload=None, timeout=20):
    req = urllib.request.Request(url, data=None if payload is None else json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

def wallet_transfers(wrpc, addresses):
    """incoming transfers by address (confirmed only)."""
    try:
        j = post(wrpc, {"jsonrpc": "2.0", "id": "0", "method": "get_transfers",
                        "params": {"in": True, "pending": False, "failed": False, "pool": True}})
        ins = (j.get("result", {}).get("in_list") or []) + (j.get("result", {}).get("pool_list") or [])
        return {t.get("address"): t for t in ins if t.get("address")}
    except Exception as e:
        log(f"wallet rpc error: {e}")
        return {}

def main():
    c = cfg()
    log("paywatch up")
    while True:
        try:
            orders = post(c["forge"] + "/orders", timeout=10).get("orders", [])
            latest = {}
            for r in orders:
                latest[r.get("order_id")] = r     # newest entry wins (forge appends corrections)
            created = [r for r in latest.values() if r.get("status") == "created"]
            if created:
                txs = wallet_transfers(c["wallet_rpc"], [r["xmr_address"] for r in created])
                # manual overrides
                md = Path(c["manual_dir"]); md.mkdir(parents=True, exist_ok=True)
                for r in created:
                    oid = r["order_id"]
                    mf = md / f"{oid}.json"
                    txid = ""
                    if mf.exists():
                        try: txid = json.loads(mf.read_text()).get("txid", "")
                        except Exception: pass
                    elif r["xmr_address"] in txs:
                        t = txs[r["xmr_address"]]
                        conf = int(t.get("confirmations", 0) or 0)
                        if t.get("locked", False) or conf < int(c["min_confirmations"]):
                            continue
                        txid = t.get("txid", "")[:80]
                    if txid:
                        j = post(c["forge"] + "/mark-paid", {"order_id": oid, "txid": txid}, timeout=600)
                        log(f"order {oid} -> {j.get('status')} (tx {txid[:16]}...)")
                        mf.unlink(missing_ok=True)
        except Exception as e:
            log(f"loop error: {e}")
        time.sleep(int(c["poll_s"]))

if __name__ == "__main__":
    main()
