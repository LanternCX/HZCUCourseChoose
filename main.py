"""只读查询已选课程或按关键词查找教学班。"""
import argparse

from courses import options, search, selected_rows, setup
from portal import connection


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keyword", nargs="?", help="不填时查询已选课程")
    parser.add_argument("--kind", choices=["01", "05"], default="01", help="01 主修，05 体育")
    parser.add_argument("--campus", action="store_true")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=10)
    args = parser.parse_args()
    if not 1 <= args.start <= args.end:
        parser.error("查询起止位置无效")
    with connection(args.campus) as session:
        context = setup(session, args.kind)
        print("学年、学期代码", context["xkxnm"], context["xkxqm"])
        if not args.keyword:
            for row in selected_rows(session, context):
                print(row["kcmc"], row["jxbmc"])
            return
        items = search(session, context, args.keyword, args.start, args.end)
        for item, row in options(session, context, items):
            print(item["kcmc"], item["jxbmc"], row.get("jsxx"), row.get("sksj"),
                  row.get("jxdd"), f"{row['yxzrs']}/{row['jxbrl']}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit(f"查询失败（{type(exc).__name__}）")
