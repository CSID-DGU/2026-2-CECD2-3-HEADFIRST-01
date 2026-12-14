# -*- coding: utf-8 -*-
"""작업 6 그림(슬롯 맞춤판): 노인 raw(train+val)의 슬롯별 건수와 같게 학습셋에서 뽑아 PCA 2차원에 그린다.
7번 주 비교와 같은 조건. test 발화 없음(emb.npz 그대로).

  C:/Users/user/anaconda3/python.exe pca_slotmatched_plot.py
"""
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.decomposition import PCA

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False
OUT = Path(__file__).resolve().parent / "out/analysis_20261201"
d = np.load(OUT / "emb.npz")
E, grp, slot, L = d["emb"][d["idx"]], d["group"], d["slot"], d["length"]
rng = np.random.default_rng(0)
raw = np.where(grp == "raw")[0]
need = Counter(slot[raw].tolist())
print("raw 슬롯", dict(need))
S = {"raw": raw}
for g in ("v3.1", "v3.2B"):
    S[g] = np.concatenate([rng.choice(np.where((grp == g) & (slot == s))[0], n, replace=False) for s, n in need.items()])
    print(g, "뽑은 건수", len(S[g]), "글자 수 중앙값", np.median(L[S[g]]))
print("raw 글자 수 중앙값", np.median(L[raw]))
allidx = np.concatenate(list(S.values()))
pca = PCA(2, random_state=0).fit(E[allidx])
ev = pca.explained_variance_ratio_
print("설명률", ev, ev.sum())
P = {g: pca.transform(E[s]) for g, s in S.items()}
COL = {"v3.1": "#8a8f98", "v3.2B": "#2a6fbb", "raw": "#d1662b"}
NAME = {"v3.1": "생성 v3.1", "v3.2B": "생성 v3.2 B", "raw": "노인 실제 발화(train+val)"}
fig, ax = plt.subplots(1, 3, figsize=(15, 5), sharex=True, sharey=True)
for a, gs, t in ((ax[0], ("v3.1", "raw"), "v3.1과 노인 실제 발화 (슬롯 맞춤)"), (ax[1], ("v3.2B", "raw"), "v3.2 B와 노인 실제 발화 (슬롯 맞춤)")):
    for g in gs:
        a.scatter(P[g][:, 0], P[g][:, 1], s=13, alpha=.6, color=COL[g], label=f"{NAME[g]} ({len(P[g])})", lw=0)
    a.set_title(t, fontsize=11)
SC = {"name": "#7b4fb5", "birth_date": "#2f8f5b", "occurred_date": "#c8a019"}
SN = {"name": "이름", "birth_date": "생년월일", "occurred_date": "발생일"}
Pa, sa = pca.transform(E[allidx]), slot[allidx]
for s in need:
    m = sa == s
    ax[2].scatter(Pa[m, 0], Pa[m, 1], s=13, alpha=.6, color=SC.get(s, "#555"), label=f"{SN.get(s, s)} ({m.sum()})", lw=0)
ax[2].set_title("같은 점을 질문 종류(슬롯)로 색칠", fontsize=11)
for a in ax:
    a.legend(frameon=False, fontsize=8.5, loc="best")
    a.set_xlabel(f"PC1 ({ev[0]:.0%})")
    a.spines[["top", "right"]].set_visible(False)
ax[0].set_ylabel(f"PC2 ({ev[1]:.0%})")
plt.tight_layout()
plt.savefig(OUT / "pca_utterances_slotmatched.png", dpi=160)
# 축이 무엇과 같이 움직이는지(참고): 글자 수, 슬롯, raw 여부
from scipy.stats import spearmanr
israw = (grp[allidx] == "raw").astype(float)
for k in (0, 1):
    print(f"PC{k+1}: 글자 수 rho {spearmanr(Pa[:, k], L[allidx])[0]:+.2f}, raw 여부 rho {spearmanr(Pa[:, k], israw)[0]:+.2f}, "
          + ", ".join(f"{SN.get(s, s)} 평균 {Pa[sa == s, k].mean():+.3f}" for s in need))
