import re, sys, statistics as st
from pathlib import Path
H = Path("hardset")
R18 = H/"results_20261118/hardset_results_20261118/test"
R19 = H/"results_20261119/v32_results_20261119/test"
R20 = H/"results_20261120_seeds/seeds_results_20261120/test"
R24 = H/"results_20261124_seeds/seeds2_results_20261124/test"
def files(first, pre):
    return [first] + [R20/f"score_test_{pre}{s}.txt" for s in (43,44)] + [R24/f"score_test_{pre}{s}.txt" for s in (45,46,47,48)]
M = {"학습 전": [R18/"score_test_untrained.txt"],
     "A′": files(R18/"score_test_Aprime.txt", "Aps"),
     "v3.2 B": files(R19/"score_test_v32B.txt", "v32Bs")}
def parse(p):
    out, sec = {}, None
    for line in Path(p).read_text(encoding="utf-8").splitlines():
        if line.startswith("### "): sec = line[4:].strip(); out[sec] = {}; continue
        if sec and line.startswith("|") and not line.startswith("|---") and not line.startswith("| 구분"):
            c = [x.strip() for x in line.strip("|").split("|")]
            def fr(x):
                m = re.match(r"(\d+)/(\d+)", x); return (int(m.group(1)), int(m.group(2))) if m else None
            out[sec][c[0]] = {"n": int(c[1]), "ok": fr(c[2]), "inf": fr(c[4]), "unc": fr(c[5])}
    return out
P = {k: [parse(f) for f in v] for k, v in M.items()}
lines = []
for sec in ("유형별", "난이도별", "질문받은 슬롯별"):
    keys = list(P["학습 전"][0][sec])
    lines.append(f"\n### {sec} — 전부 맞힌 문항 수(JGA)\n")
    lines.append("| 구분 | n | 학습 전 | A′ 7회 평균 (최소 ~ 최대) | v3.2 B 7회 평균 (최소 ~ 최대) | B − A′ | v3.2 B seed 42 |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for k in keys:
        n = P["학습 전"][0][sec][k]["n"]
        b = P["학습 전"][0][sec][k]["ok"][0]
        a = [r[sec][k]["ok"][0] for r in P["A′"]]; v = [r[sec][k]["ok"][0] for r in P["v3.2 B"]]
        lines.append(f"| {k} | {n} | {b} | {st.mean(a):.1f} ({min(a)} ~ {max(a)}) | {st.mean(v):.1f} ({min(v)} ~ {max(v)}) | {st.mean(v)-st.mean(a):+.1f} | {v[0]} |")
    if sec == "유형별":
        lines.append(f"\n### {sec} — UNCERTAIN을 놓친 문항 수(값을 지어낸 문항, 7회 평균)\n")
        lines.append("| 구분 | 정답이 UNCERTAIN인 문항 | 학습 전 | A′ | v3.2 B |")
        lines.append("|---|---:|---:|---:|---:|")
        for k in keys:
            u = P["학습 전"][0][sec][k]["unc"]
            if not u: continue
            miss = lambda rs: st.mean(r[sec][k]["unc"][1]-r[sec][k]["unc"][0] for r in rs)
            lines.append(f"| {k} | {u[1]} | {u[1]-u[0]} | {miss(P['A′']):.1f} | {miss(P['v3.2 B']):.1f} |")
print("\n".join(lines))
tot = lambda rs: [sum(x["ok"][0] for x in r["유형별"].values()) for r in rs]
print("\ncheck totals:", tot(P["학습 전"]), tot(P["A′"]), tot(P["v3.2 B"]))
