#!/usr/bin/env python3
"""鄉鎮名剝尾共用小模組（唯一定義；run_batch／geo_collect／spec_pack／site_xref／page_gate 都呼叫這裡）。

規則：只剝一個「區鎮鄉市」尾字；剝完少於 2 字就不剝（新市、北區這類地名本身帶尾字）。
中壢區→中壢、集集鎮→集集、仁愛鄉→仁愛、南投市→南投、新市區→新市、新市→新市、北區→北區。

  python3 scripts/townname.py --selftest
"""
import sys

SUFFIXES = "區鎮鄉市"


def strip_district_suffix(name):
    n = (name or "").strip()
    return n[:-1] if len(n) >= 3 and n[-1] in SUFFIXES else n


def selftest():
    cases = [("中壢區", "中壢"), ("集集鎮", "集集"), ("仁愛鄉", "仁愛"), ("南投市", "南投"),
             ("新市區", "新市"), ("新市", "新市"), ("北區", "北區"), (" 大溪區 ", "大溪"), ("", ""), (None, "")]
    bad = [(a, w, strip_district_suffix(a)) for a, w in cases if strip_district_suffix(a) != w]
    for b in bad:
        print("FAIL", b)
    print("townname selftest：" + ("全過" if not bad else f"{len(bad)} 項失敗"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv else 2)
