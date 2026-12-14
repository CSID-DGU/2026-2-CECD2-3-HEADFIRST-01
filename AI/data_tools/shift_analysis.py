# -*- coding: utf-8 -*-
"""작업 6(PCA) · 7(domain shift). 방식은 out/analysis_20261201/SHIFT_PLAN_20261201.md (계산 전에 고정).

  C:/Users/user/anaconda3/python.exe shift_analysis.py
"""
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False
OUT = Path(__file__).resolve().parent / "out/analysis_20261201"
d = np.load(OUT / "emb.npz")
E, idx, grp, slot, act, key = d["emb"][d["idx"]], d["idx"], d["group"], d["slot"], d["act"], d["key"]
SETS = ["v3", "v3.1", "v3.2A", "v3.2B"]
rng = np.random.default_rng(0)
I = {g: np.where(grp == g)[0] for g in SETS + ["raw", "hard_dev"]}

# RBF 폭: 전체에서 고르게 뽑은 표본의 중앙값 거리(하나만 사용)
pool = np.concatenate([rng.choice(v, 100, replace=False) for v in I.values()])
D2 = 2 - 2 * E[pool] @ E[pool].T
GAMMA = 1 / np.median(D2[np.triu_indices(len(pool), 1)])
PCS = PCA(100, random_state=0).fit(E[np.concatenate([rng.choice(v, min(250, len(v)), replace=False) for v in I.values()])])


def kern(a, b):
    return np.exp(-GAMMA * (2 - 2 * E[a] @ E[b].T))


def mmd2(a, b):
    """복원 추출로 같은 원본이 두 번 나와도 자기 자신끼리의 쌍은 빼고 평균"""
    def within(x):
        return kern(x, x)[x[:, None] != x[None, :]].mean()
    return within(a) + within(b) - 2 * kern(a, b).mean()


def lab(i, mode):
    return {"none": "", "slot": slot[i], "cell": f"{slot[i]}|{act[i]}"}[mode]


def by_label(g, mode):
    out = {}
    for i in I[g]:
        out.setdefault(lab(i, mode), []).append(i)
    return {k: np.array(v) for k, v in out.items()}


BY = {(g, m): by_label(g, m) for g in SETS for m in ("none", "slot", "cell")}


def matched(g, ref, mode, replace=True, part=None):
    """ref 표본의 슬롯(또는 슬롯×라벨) 개수와 같게 학습셋에서 뽑는다"""
    res = []
    for k, n in Counter(lab(i, mode) for i in ref).items():
        pool_ = BY[(g, mode)][k]
        if part is not None:
            pool_ = pool_[np.isin(pool_, part)]
        res.append(rng.choice(pool_, n, replace=replace or n > len(pool_)))
    return np.concatenate(res)


def boot(target):
    if target == "hard_dev":
        return rng.choice(I[target], len(I[target]))
    vids = np.unique(key[I["raw"]])
    return np.concatenate([I["raw"][key[I["raw"]] == v] for v in rng.choice(vids, len(vids))])


def auc(a, b):
    y = np.r_[np.zeros(len(a)), np.ones(len(b))]
    ix = np.r_[a, b]
    X = PCS.transform(E[ix])
    # 같은 영상 / 같은 문장은 한 겹에만
    gk = np.array([key[i] if grp[i] == "raw" else f"t{idx[i]}" for i in ix])
    s = np.zeros(len(y))
    for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=0).split(X, y, gk):
        m = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=2000)).fit(X[tr], y[tr])
        s[te] = m.decision_function(X[te])
    return roc_auc_score(y, s)


def ci(v):
    return [float(np.mean(v)), float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


res = {}
for target, modes in (("raw", ("slot", "cell", "none")), ("hard_dev", ("slot", "none"))):
    for mode in modes:
        v = {g: [] for g in SETS}
        for _ in range(200):
            t = boot(target)
            for g in SETS:
                v[g].append(mmd2(t, matched(g, t, mode)))
        v = {g: np.array(x) for g, x in v.items()}
        u = {g: [auc(matched(g, I[target], mode, replace=False), I[target]) for _ in range(30)] for g in SETS}
        res[f"{target}|{mode}"] = dict(mmd={g: ci(v[g]) for g in SETS}, auc={g: ci(u[g]) for g in SETS},
                                       diff={f"{b}-{a}": ci(v[b] - v[a]) for a, b in (("v3", "v3.1"), ("v3.1", "v3.2A"), ("v3.1", "v3.2B"), ("v3", "v3.2B"))})
        print(f"\n[{target} / {mode}]")
        for g in SETS:
            print(f"  {g:6s} MMD2 {res[f'{target}|{mode}']['mmd'][g][0]:.4f} [{res[f'{target}|{mode}']['mmd'][g][1]:.4f}, {res[f'{target}|{mode}']['mmd'][g][2]:.4f}]  AUC {np.mean(u[g]):.3f}")
        for k, c in res[f"{target}|{mode}"]["diff"].items():
            print(f"  차이 {k}: {c[0]:+.4f} [{c[1]:+.4f}, {c[2]:+.4f}]")

base, base_auc = [], []
for _ in range(100):
    p = rng.permutation(I["v3.2B"])
    a, b = p[:len(p) // 2], p[len(p) // 2:]
    x1, x2 = (matched("v3.2B", I["raw"], "slot", part=h) for h in (a, b))
    base.append(mmd2(x1, x2))
    if len(base) <= 30:
        base_auc.append(auc(matched("v3.2B", I["raw"], "slot", False, a), matched("v3.2B", I["raw"], "slot", False, b)))
res["baseline_half"] = dict(mmd=ci(base), auc=ci(base_auc))
print("\n기준값(v3.2B 반으로 나눔) MMD2", res["baseline_half"]["mmd"], "AUC", res["baseline_half"]["auc"])

# raw 슬롯별 건수, 길이
print("raw 칸", Counter(zip(slot[I["raw"]].tolist(), act[I["raw"]].tolist())))
for g in SETS:
    c = Counter(zip(slot[I[g]].tolist(), act[I[g]].tolist()))
    print(g, "학습셋 칸", {f"{k[0]}|{k[1]}": c[k] for k in set(zip(slot[I["raw"]].tolist(), act[I["raw"]].tolist()))})
res["len_median"] = {g: float(np.median(d["length"][I[g]])) for g in I}
print("발화 길이 중앙값", res["len_median"])

# PCA 그림: 같은 건수
samp = {g: rng.choice(I[g], min(250, len(I[g])), replace=False) for g in ("v3.1", "v3.2B", "raw", "hard_dev")}
pca = PCA(2, random_state=0).fit(E[np.concatenate(list(samp.values()))])
res["pca_var"] = pca.explained_variance_ratio_.tolist()
print("PCA 설명률", res["pca_var"])
COL = {"v3.1": "#8a8f98", "v3.2B": "#2a6fbb", "raw": "#d1662b", "hard_dev": "#2f8f5b"}
NAME = {"v3.1": "생성 v3.1", "v3.2B": "생성 v3.2 B", "raw": "노인 실제 발화(train+val)", "hard_dev": "하드셋 dev"}
fig, ax = plt.subplots(1, 3, figsize=(15, 5), sharex=True, sharey=True)
P = {g: pca.transform(E[s]) for g, s in samp.items()}
for a, gs, t in ((ax[0], ("v3.1", "raw"), "v3.1과 노인 실제 발화"), (ax[1], ("v3.2B", "raw"), "v3.2 B와 노인 실제 발화"), (ax[2], ("v3.1", "v3.2B", "hard_dev"), "하드셋 dev")):
    for g in gs:
        a.scatter(P[g][:, 0], P[g][:, 1], s=13, alpha=.6, color=COL[g], label=f"{NAME[g]} ({len(P[g])})", lw=0)
    a.set_title(t, fontsize=11)
    a.legend(frameon=False, fontsize=8.5, loc="best")
    a.set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]:.0%})")
    a.spines[["top", "right"]].set_visible(False)
ax[0].set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]:.0%})")
plt.tight_layout()
plt.savefig(OUT / "pca_utterances.png", dpi=160)
(OUT / "shift_result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
