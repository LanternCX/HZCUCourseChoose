"""正方自主选课。查询和写入分离，不自动重试写入。"""
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from course_fields import DETAIL, LIMITS, LIST, SELECTED, SUBMIT
from portal import BASE, login, request

ENTRY = BASE + "/xsxk/zzxkyzb_cxZzxkYzbIndex.html?doType=details&gnmkdm=N253512&layout=default"


def fields(page):
    return {i.get("id") or i.get("name"): i.get("value", "") for i in page.select("input")}


def api(s, name, data):
    r = request(s, BASE + "/xsxk/zzxkyzb" + name + ".html?gnmkdm=N253512", data)
    if "/xtgl/login" in r.url:
        raise ConnectionError("登录过期")
    return r


def setup(s, kind, term=None):
    s.headers.pop("X-Requested-With", None)
    if urlsplit(login(s).url).path != "/xtgl/index_initMenu.html":
        raise SystemExit("登录未确认，停止")
    page = BeautifulSoup(request(s, ENTRY).content, "html.parser")
    v = fields(page)
    if page.select_one("#iskxk") and v.get("iskxk") != "1":
        raise SystemExit("当前不属于选课阶段")
    if term and (v.get("xkxnm"), v.get("xkxqm")) != term:
        raise SystemExit("学期不匹配")
    tabs = page.select(f'[id^="tab_kklx_{kind}_"]')
    if len(tabs) != 1:
        raise SystemExit("选课类别缺失或不唯一")
    _, _, kind, batch, year, major = tabs[0]["id"].split("_")
    s.headers.update({"Referer": ENTRY, "X-Requested-With": "XMLHttpRequest"})
    params = dict(kklxdm=kind, xkkz_id=batch, njdm_id=year, zyh_id=major,
                  xszxzt=v["xszxzt"], kspage=0, jspage=0)
    display = api(s, "_cxZzxkYzbDisplay", params)
    v.update(fields(BeautifulSoup(display.content, "html.parser")))
    v.update(params)
    v["jg_id"] = v["jg_id_1"]
    return v


def query(s, v, name, keys, **extra):
    return api(s, name, {k: v.get(k, "") for k in keys} | extra).json()



def selected_rows(s, v):
    rows = query(s, v, "_cxZzxkYzbChoosedDisplay", SELECTED)
    if not isinstance(rows, list):
        raise ValueError("已选列表格式异常")
    return rows


def search(s, v, keyword, start=1, end=10):
    result = query(s, v, "_cxZzxkYzbPartDisplay", LIST, kspage=start, jspage=end,
                   **{"filter_list[0]": keyword})
    if result.get("flag") != "1" or not isinstance(result.get("tmpList"), list):
        raise ValueError("课程查询未成功")
    return result["tmpList"]


def sections(s, v, item):
    return query(s, v, "jk_cxJxbWithKchZzxkYzb", DETAIL,
                 **{k: item.get(k, "") for k in ("kch_id", "cxbj", "fxbj", "dzm")})


def options(s, v, items):
    cache = {}
    for item in items:
        key = tuple(item.get(k) for k in ("kch_id", "cxbj", "fxbj", "dzm"))
        if key not in cache:
            cache[key] = {r["jxb_id"]: r for r in sections(s, v, item)}
        yield item, cache[key][item["jxb_id"]]


def payload(v, item, row, children=()):
    if row["jxb_id"] != item["jxb_id"]:
        raise ValueError("教学班不匹配")
    group = [row, *children]
    if len(group) != int(item["jxbzls"]) or any(
        child["fjxb_id"] != row["jxb_id"] for child in children
    ):
        raise ValueError("联选教学班不完整或父班不匹配")
    ids = [r["do_jxb_id"] for r in group]
    if not all(ids) or len(set(ids)) != len(ids):
        raise ValueError("提交标识为空或重复")
    data = {k: v[k] for k in SUBMIT}
    data.update(qz=v.get("qz", "0"), jcxx_id="", kch_id=item["kch_id"],
                kcmc=f"({item['kch']}){item['kcmc']} - {item['xf']} 学分",
                sxbj=str(int(any(v[k] == "1" for k in LIMITS))),
                jxb_ids=",".join(ids), xxkbj=item["xxkbj"], cxbj=item["cxbj"])
    return data


def submit_once(s, data):
    return api(s, "jk_xkBcZyZzxkYzb", data).json()
