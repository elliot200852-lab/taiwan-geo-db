#!/usr/bin/env python3
"""範本要模型「看一眼資料」時用的唯讀小工具（取代模型自己寫 `python3 -c`：白名單不給 -c）。只讀檔、不連網、不寫檔。

    .venv/bin/python3 -I scripts/geo_peek.py nfkc <檔> [<引文>…]      # 無引文：印 NFKC 正規化後全文；有引文：逐條比對（兩邊都 NFKC），印 FOUND／MISSING 與前後文
    .venv/bin/python3 -I scripts/geo_peek.py xls <檔> [--sheet <名稱或序號>] [--max-rows N]   # .xls／.xlsx 轉成 TSV 文字（表六面積等）；無 --sheet 印所有工作表的名稱與列數
    .venv/bin/python3 scripts/geo_peek.py --selftest

為什麼要 NFKC：BOCH 內文有 CJK 相容字（「獵」「行」「輪」等），引文比對前必須正規化，否則同一個字比不中。
退出碼：0＝成功（nfkc：引文全部找到）｜1＝nfkc 有引文找不到｜2＝參數或檔案錯。
"""
import argparse
import sys
import unicodedata
from pathlib import Path


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def cmd_nfkc(path, needles):
    text = nfkc(Path(path).read_text(encoding="utf-8", errors="replace"))
    if not needles:
        print(text)
        return 0
    miss = 0
    for n in needles:
        nn = nfkc(n)
        i = text.find(nn)
        if i < 0:
            miss += 1
            print(f"MISSING\t{n}")
        else:
            print(f"FOUND\t{n}\t…{text[max(0, i - 20): i + len(nn) + 20]}…".replace("\n", " "))
    return 1 if miss else 0


def rows_xls(path):
    import xlrd
    wb = xlrd.open_workbook(path)
    for sh in wb.sheets():
        yield sh.name, [[sh.cell_value(r, c) for c in range(sh.ncols)] for r in range(sh.nrows)]


def rows_xlsx(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        yield ws.title, [list(r) for r in ws.iter_rows(values_only=True)]


def cell(v):
    if v is None:
        return ""
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v).replace("\t", " ").replace("\n", " ")


def cmd_xls(path, sheet, max_rows):
    p = Path(path)
    if not p.is_file():
        print(f"找不到檔案：{path}", file=sys.stderr)
        return 2
    gen = rows_xlsx if p.suffix.lower() == ".xlsx" else rows_xls
    try:
        sheets = list(gen(str(p)))
    except Exception as e:
        print(f"讀不了 {path}：{type(e).__name__}: {str(e)[:120]}", file=sys.stderr)
        return 2
    if sheet is None:
        for i, (name, rows) in enumerate(sheets):
            print(f"[{i}] {name}\t{len(rows)} 列")
        return 0
    pick = None
    for i, (name, rows) in enumerate(sheets):
        if name == sheet or str(i) == sheet:
            pick = rows
            break
    if pick is None:
        print(f"沒有工作表 {sheet!r}", file=sys.stderr)
        return 2
    for r in pick[:max_rows]:
        print("\t".join(cell(v) for v in r))
    return 0


def selftest():
    import tempfile
    ok = True

    def check(name, cond):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + name)
        ok = ok and cond
    check("nfkc 相容字：⾏（U+2F8F）與 行 正規化後相同", nfkc("⾏政") == "行政" and nfkc("獵") == "獵")
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "a.txt"
        f.write_text("⾏政區的⽅法與⾏動", encoding="utf-8")
        check("nfkc 引文比對：相容字全文 vs 一般字引文 → FOUND（rc 0）", cmd_nfkc(str(f), ["行政區"]) == 0)
        check("nfkc 引文找不到 → rc 1", cmd_nfkc(str(f), ["不存在的句子"]) == 1)
        try:
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "表六"
            ws.append(["區域別", "面積", "戶數"])
            ws.append(["桃園區", 34.0462, 100.0])
            x = Path(d) / "t.xlsx"
            wb.save(x)
            import io
            import contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                r1 = cmd_xls(str(x), None, 50)
                r2 = cmd_xls(str(x), "表六", 50)
            check("xlsx 轉文字：列出工作表、印 TSV（浮點整數去 .0）", r1 == 0 and r2 == 0 and "桃園區\t34.0462\t100" in buf.getvalue() and "表六\t2 列" in buf.getvalue())
        except ImportError:
            print("SKIP xlsx（沒有 openpyxl）")
        bad = Path(d) / "x.xls"
        bad.write_text("不是 xls", encoding="utf-8")
        import contextlib
        import io
        with contextlib.redirect_stderr(io.StringIO()):
            check("壞 xls／缺檔 → rc 2 不丟例外", cmd_xls(str(bad), None, 5) == 2 and cmd_xls(str(Path(d) / "nope.xls"), None, 5) == 2)
    print("SELFTEST OK" if ok else "SELFTEST FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description="geo 範本用的唯讀小工具（nfkc／xls）")
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("nfkc")
    a.add_argument("file")
    a.add_argument("needles", nargs="*")
    b = sub.add_parser("xls")
    b.add_argument("file")
    b.add_argument("--sheet")
    b.add_argument("--max-rows", type=int, default=200)
    ns = ap.parse_args()
    if ns.selftest:
        return selftest()
    if ns.cmd == "nfkc":
        if not Path(ns.file).is_file():
            print(f"找不到檔案：{ns.file}", file=sys.stderr)
            return 2
        return cmd_nfkc(ns.file, ns.needles)
    if ns.cmd == "xls":
        return cmd_xls(ns.file, ns.sheet, ns.max_rows)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
