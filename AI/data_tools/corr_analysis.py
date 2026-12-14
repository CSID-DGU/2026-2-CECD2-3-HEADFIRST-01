# -*- coding: utf-8 -*-
"""작업 8: 학습 데이터 추가량과 성능 변화의 상관 (설명용. 보강 방향 결정에 쓰지 않음).

  C:/Users/user/anaconda3/python.exe corr_analysis.py
읽는 것: 학습셋, build_report, 하드 dev 예측, 하드 test '점수표'(건수만, 문항 내용 없음)
방법 (계산 전에 고정)
  - 주 분석: 하드셋 유형 10개, x = 유형별 추가 문장 수, y = 하드 test 정답 수 변화(v3.2 B - A', seed 42~48 7회 평균)
    Spearman 순위 상관, 순열 검정 10만 회 양측. 유의 기준 p<0.05
  - 보조: 1) v3.2 A(더하기만) 2) 하드 dev 3) 유형 6·7을 합친 9개 4) 남은 여지(A'가 틀린 문항 수)를 통제한 편순위상관
    5) 슬롯×라벨 14칸: x = 학습 action 수의 변화, y = 재현율 변화 6) 다변량 회귀(점 10개라 참고용)
"""
import json
import re
import sys
from collections import Counter
from itertools import permutations, product
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from score_hard import judge, load  # noqa: E402

OUT = ROOT / "out/analysis_20261201"
OUT.mkdir(parents=True, exist_ok=True)
H = ROOT / "hardset"
T = {"18": H / "results_20261118/hardset_results_20261118", "19": H / "results_20261119/v32_results_20261119",
     "20": H / "results_20261120_seeds/seeds_results_20261120", "24": H / "results_20261124_seeds/seeds2_results_20261124"}
PRE = {"A": ("18", "Aprime", "Aps"), "v32A": ("19", "v32A", "v32As"), "v32B": ("19", "v32B", "v32Bs")}  # "A" = A'(v3.1)
rng = np.random.default_rng(0)


def paths(m, kind, pat):
    d, first, pre = PRE[m]
    return ([T[d] / kind / pat.format(first)] + [T["20"] / kind / pat.format(f"{pre}{s}") for s in (43, 44)]
            + [T["24"] / kind / pat.format(f"{pre}{s}") for s in (45, 46, 47, 48)])


def frac(s):
    m = re.match(r"(\d+)/(\d+)", s)
    return (int(m.group(1)), int(m.group(2))) if m else None


def parse(p):
    out, sec = {}, None
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.startswith("### "):
            sec = line[4:].strip()
            out[sec] = {}
        elif sec and line.startswith("|") and not line.startswith(("|---", "| 구분")):
            c = [v.strip() for v in line.strip("|").split("|")]
            out[sec][c[0].rstrip(" *")] = dict(ok=frac(c[2])[0], INFORM=frac(c[4]), UNCERTAIN=frac(c[5]))
    return out


def spear_exact(a, b):
    """n=10 전수 순열(3,628,800개)로 정확한 양측 p."""
    ra, rb = stats.rankdata(a), stats.rankdata(b)
    za, zb = (ra - ra.mean()) / ra.std(), (rb - rb.mean()) / rb.std()
    r = za @ zb / len(za)
    perms = np.array(list(permutations(range(len(za)))), dtype=np.int8)
    return r, float(np.mean(np.abs(zb[perms] @ za / len(za)) >= abs(r) - 1e-12))


def spear(a, b, n=100000):
    ra, rb = stats.rankdata(a), stats.rankdata(b)
    za, zb = (ra - ra.mean()) / ra.std(), (rb - rb.mean()) / rb.std()
    r = za @ zb / len(za)
    pm = np.array([za @ rng.permutation(zb) / len(za) for _ in range(n)])
    return r, (np.sum(np.abs(pm) >= abs(r) - 1e-12) + 1) / (n + 1)


def partial(a, b, c, n=20000):
    ra, rb, rc = map(stats.rankdata, (a, b, c))
    ea, eb = (u - np.polyval(np.polyfit(rc, u, 1), rc) for u in (ra, rb))
    r = np.corrcoef(ea, eb)[0, 1]
    pm = np.array([np.corrcoef(ea, rng.permutation(eb))[0, 1] for _ in range(n)])
    return r, (np.sum(np.abs(pm) >= abs(r) - 1e-12) + 1) / (n + 1)


test = {m: [parse(p) for p in paths(m, "test", "score_test_{}.txt")] for m in PRE}
types = list(test["A"][0]["유형별"])
slots = list(test["A"][0]["질문받은 슬롯별"])
TS = {m: np.array([[r["유형별"][t]["ok"] for t in types] for r in test[m]], float) for m in PRE}
DS = {}
for m in PRE:
    rows = []
    for p in paths(m, "dev", "pred_dev_{}.jsonl"):
        c = Counter()
        for r in load(p):
            c[int(r["dialogue_id"][1:3])] += bool(judge(r)["all"])
        rows.append([c[int(t.split()[0])] for t in types])
    DS[m] = np.array(rows, float)
print("합계 검산 test", {m: TS[m].sum(1).astype(int).tolist() for m in PRE})
print("합계 검산 dev", {m: DS[m].sum(1).astype(int).tolist() for m in PRE})

# 유형별 추가 문장 수 = build_report의 통과 건수를 make_v32.py T(id, 유형, ...)의 유형으로 묶음
kind = {a: int(b) for a, b in re.findall(r'T\("([A-Z]-\w+-[A-Z]+)",\s*(\d+),', (ROOT / "make_v32.py").read_text(encoding="utf-8"))}
add, miss = Counter(), []
for a, n in re.findall(r"\| ([A-Z]-\w+-[A-Z]+) \| \d+ \| (\d+) \|", (ROOT / "out/v32/build_report.md").read_text(encoding="utf-8")):
    if a in kind:
        add[kind[a]] += int(n)
    else:
        miss.append((a, n))
print("추가 문장", dict(sorted(add.items())), "합계", sum(add.values()), "유형 못 찾음", miss)
x = np.array([add[int(t.split()[0])] for t in types], float)

res = []


def rec(name, n, r):
    res.append((name, n, float(r[0]), float(r[1])))
    print(f"{name}: n={n} rho={r[0]:+.2f} p={r[1]:.3f}")


def gain(D, m):
    return D[m].mean(0) - D["A"].mean(0)


def merge67(v):
    w = v.copy()
    w[5] += w[6]
    return np.delete(w, 6)


tb, ta, db = gain(TS, "v32B"), gain(TS, "v32A"), gain(DS, "v32B")
head = 20 - TS["A"].mean(0)
rec("주 분석: 추가 문장 수 vs test 변화(B)", 10, spear_exact(x, tb))
rec("보조 1: 추가 문장 수 vs test 변화(A)", 10, spear_exact(x, ta))
rec("보조 2: 추가 문장 수 vs dev 변화(B)", 10, spear_exact(x, db))
rec("보조 3: 유형 6·7 합친 9개, test 변화(B)", 9, spear(merge67(x), merge67(tb)))
rec("보조 4: 남은 여지 통제 편순위상관, test 변화(B)", 10, partial(x, tb, head))
rec("참고: 추가 문장 수 vs 남은 여지", 10, spear(x, head))
rec("참고: 남은 여지 vs test 변화(B)", 10, spear(head, tb))
for i, t in enumerate(types):
    print(f"  {t}: 추가 {x[i]:.0f} test B{tb[i]:+.2f} A{ta[i]:+.2f} dev B{db[i]:+.2f} 남은여지 {head[i]:.1f}")
loo = [float(stats.spearmanr(np.delete(x, i), np.delete(tb, i))[0]) for i in range(10)]
print("유형 하나씩 빼기 rho", [round(v, 2) for v in loo])
seed = [float(stats.spearmanr(x, TS["v32B"][i] - TS["A"][i])[0]) for i in range(7)]
print("seed별 rho", [round(v, 2) for v in seed])


def cells(p):
    c = Counter()
    for line in open(p, encoding="utf-8"):
        tgt = json.loads(json.loads(line)["messages"][-1]["content"])
        for a in tgt["actions"]:
            c[(a["slot"], a["act"])] += 1
    return c


c0 = cells(Path.home() / "Documents/카카오톡 받은 파일/v31_trainset/sft_train_v3_1.jsonl")
c1 = cells(ROOT / "out/v32_release_20261119/sft_train_v3_2_B.jsonl")
cell = []
for s, act in product(slots, ("INFORM", "UNCERTAIN")):
    n = test["A"][0]["질문받은 슬롯별"][s][act][1]
    f = {m: np.mean([r["질문받은 슬롯별"][s][act][0] for r in test[m]]) / n for m in ("A", "v32B")}
    cell.append((s, act, n, c0[(s, act)], c1[(s, act)], float(f["A"]), float(f["v32B"])))
    print(f"  {s:15s}{act:10s} 평가 {n:2d} 학습 {c0[(s, act)]:4d}→{c1[(s, act)]:4d} 재현 {f['A']:.3f}→{f['v32B']:.3f}")
cx = np.array([c[4] - c[3] for c in cell], float)
cy = np.array([c[6] - c[5] for c in cell])
share = {s: [c[(s, "UNCERTAIN")] / (c[(s, "UNCERTAIN")] + c[(s, "INFORM")]) for c in (c0, c1)] for s in slots}
sx = np.array([share[s][1] - share[s][0] for s in slots])
by = {a: np.array([c[6] - c[5] for c in cell if c[1] == a]) for a in ("INFORM", "UNCERTAIN")}
rec("보조 5: 슬롯×라벨 14칸, action 수 변화 vs 재현율 변화", 14, spear(cx, cy))
rec("보조 5b: 슬롯 7개, UNCERTAIN 비율 변화 vs UNCERTAIN 재현율 변화", 7, spear(sx, by["UNCERTAIN"]))
rec("보조 5c: 슬롯 7개, UNCERTAIN 비율 변화 vs INFORM 재현율 변화", 7, spear(sx, by["INFORM"]))


def z(v):
    return (v - v.mean()) / v.std()


X, Y = np.column_stack([np.ones(10), z(x), z(head)]), z(tb)
b = np.linalg.lstsq(X, Y, rcond=None)[0]
r2 = 1 - ((Y - X @ b) ** 2).sum() / (Y @ Y)
press = 0
for i in range(10):
    k = np.arange(10) != i
    press += (Y[i] - X[i] @ np.linalg.lstsq(X[k], Y[k], rcond=None)[0]) ** 2
loo_r2 = 1 - press / (Y @ Y)
print(f"다변량(참고) 변화 ~ 추가 문장 {b[1]:+.2f} + 남은 여지 {b[2]:+.2f}, R2={r2:.2f}, 하나 빼고 예측 R2={loo_r2:.2f}")
print("UNCERTAIN 비율", {s: [round(v, 3) for v in share[s]] for s in slots})
(OUT / "corr_result.json").write_text(json.dumps(dict(
    types=types, added=x.tolist(), test_gain_B=tb.tolist(), test_gain_A=ta.tolist(), dev_gain_B=db.tolist(), headroom=head.tolist(),
    results=res, loo_rho=loo, seed_rho=seed, cells=cell, unc_share=share, ols=[float(b[1]), float(b[2]), float(r2), float(loo_r2)]),
    ensure_ascii=False, indent=1), encoding="utf-8")

fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.8))
ax[0].axhline(0, color="#999", lw=.8)
ax[0].scatter(x, tb, s=46, color="#2a6fbb")
for i, t in enumerate(types):
    dx, dy, ha = {0: (8, -4, "left"), 1: (8, 2, "left"), 3: (0, 8, "center"), 4: (8, -10, "left"), 5: (-8, 2, "right"),
                  6: (-8, -10, "right"), 8: (8, 5, "left"), 9: (8, -10, "left")}.get(i, (8, 4, "left"))
    ax[0].annotate(t, (x[i], tb[i]), xytext=(dx, dy), ha=ha, textcoords="offset points", fontsize=9)
ax[0].set_xlabel("유형별로 추가한 학습 문장 수")
ax[0].set_ylabel("하드 test 정답 수 변화 (20문항 중, v3.2 B - A′)")
ax[0].set_title(f"유형 10개: 순위 상관 ρ = {res[0][2]:+.2f}, p = {res[0][3]:.3f}", fontsize=11)
ax[0].margins(x=.24, y=.14)
ax[1].axhline(0, color="#999", lw=.8)
for act, col, mk in (("INFORM", "#2a6fbb", "o"), ("UNCERTAIN", "#d1662b", "s")):
    k = [i for i, c in enumerate(cell) if c[1] == act]
    ax[1].scatter(cx[k], cy[k] * 100, color=col, marker=mk, s=44, label=act)
    for i in k:
        ax[1].annotate(cell[i][0], (cx[i], cy[i] * 100), xytext=(0, -13 if cell[i][0] in ("name", "reply_channel") and (act == "INFORM") == (cell[i][0] == "name") else 7), ha="center", textcoords="offset points", fontsize=8, color=col)
ax[1].legend(frameon=False)
ax[1].set_xlabel("학습 데이터 action 수 변화 (v3.1 → v3.2 B)")
ax[1].set_ylabel("하드 test 재현율 변화 (%p)")
r5 = [q for q in res if q[0].startswith("보조 5:")][0]
ax[1].set_title(f"슬롯 × 라벨 14칸: ρ = {r5[2]:+.2f}, p = {r5[3]:.3f}", fontsize=11)
ax[1].margins(x=.16, y=.1)
for a in ax:
    a.spines[["top", "right"]].set_visible(False)
plt.tight_layout()
plt.savefig(OUT / "corr_add_vs_gain.png", dpi=160)
