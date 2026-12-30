"""uv run --locked watch_pe.py [--until YYYY-MM-DDTHH:MM]  默认只查询一次。"""
import argparse
import fcntl
import json
from pathlib import Path
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from courses import payload, search, sections, selected_rows, setup, submit_once
from portal import connection

ZONE = ZoneInfo("Asia/Shanghai")


def now():
    return datetime.now(ZONE)


def log(*args):
    print(now().isoformat(timespec="seconds"), *args, flush=True)


def selected(s, v):
    rows = selected_rows(s, v)
    if not rows:
        raise ValueError("无法确认已选清单")
    if any(r["jxbmc"] == target["jxbmc"] for r in rows):
        return True
    if any(target["kcmc"] == r["kcmc"] for r in rows):
        raise SystemExit("已有同名课程，停止")
    return False


def find(s, v):
    item, = [r for r in search(s, v, target["kcmc"]) if r["jxbmc"] == target["jxbmc"]
             and r["kcmc"] == target["kcmc"] and r["kch"] == target["kch"] and r["jxbzls"] == "1"]
    return item


def inspect_seats(s, v, item):
    rows = sections(s, v, item)
    row, = [r for r in rows if r["jxb_id"] == item["jxb_id"]
            and target["teacher"] in r["jsxx"].split("/") and r["sksj"] == target["sksj"]]
    used, capacity = int(row["yxzrs"]), int(row["jxbrl"])
    log(target["jxbmc"], used, "/", capacity)
    return row if 0 <= used < capacity else None


def submit(s, v, item, row):
    data = payload(v, item, row)
    try:
        result = submit_once(s, data)
        log("提交返回", result.get("flag"))
    except Exception as exc:
        log("提交结果未知", type(exc).__name__)
    for delay in (1, 10, 30):
        time.sleep(delay)
        try:
            if selected(s, v):
                log("已回查确认选上", target["jxbmc"])
                return
        except Exception as exc:
            log("回查异常", type(exc).__name__)
    raise SystemExit("未确认选上，停止重发，请核对已选列表")


def run(s, until):
    v = None
    failures = 0
    while not until or now() < until:
        try:
            if v is None:
                v = setup(s, "05", (target["xkxnm"], target["xkxqm"]))
                if selected(s, v):
                    log("已选", target["jxbmc"])
                    return
                item = find(s, v)
            row = inspect_seats(s, v, item)
            if not until:
                return
            if row and selected(s, v):
                log("已选", target["jxbmc"])
                return
            failures = 0
        except (requests.Timeout, requests.ConnectionError, ConnectionError) as exc:
            failures += 1
            if failures >= 3 or not until:
                raise
            if isinstance(exc, ConnectionError):
                v = None
            log("查询中断，等待恢复", type(exc).__name__)
            time.sleep(60 * failures)
            continue
        if row and now() < until:
            return submit(s, v, item, row)
        time.sleep(max(0, min(60, (until - now()).total_seconds())))
    log("监控到期")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--until", type=datetime.fromisoformat)
    parser.add_argument("--campus", action="store_true")
    args = parser.parse_args()
    target = json.loads((Path(__file__).with_name(".hzcu-pe.json")).read_text())
    if args.until and args.until.tzinfo:
        parser.error("请输入不带时区的北京时间")
    with open(__file__) as lock, connection(args.campus) as session:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            run(session, args.until.replace(tzinfo=ZONE) if args.until else None)
        except Exception as error:
            raise SystemExit("监控停止 " + type(error).__name__)
