"""실제 노인 발화(raw train 189 + raw val 62)를 유형 묶음별로 채점한다. raw test는 읽지 않는다.

  python -I score_raw_by_type.py
입력: 확정 유형 태그(out/raw_types/raw_type_tags_confirmed_20261128.csv), 수현 예측(train 12/6, val 11/20 · 11/24)
출력: out/raw_types/rawtrainval_type_table.csv(문항별), out/raw_types/rawtrainval_type_result.json, 화면 요약
묶음: 유형 1만 / 유형 2 ~ 10 포함 / 유형 없음(값만 말함) / 별칭만(A)
"""
import csv
import json
import random
import sys
from collections import defaultdict
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from score_hard import judge, load  # noqa: E402

H = ROOT / "hardset"
TR = H / "results_20261206_rawtrain" / "rawtrain189_results_20261206"
S = H / "results_20261120_seeds" / "seeds_results_20261120" / "rawval62"
S2 = H / "results_20261124_seeds" / "seeds2_results_20261124" / "rawval62"
SEEDS = (42, 43, 44, 45, 46, 47, 48)
TAGS = ROOT / "out" / "raw_types" / "raw_type_tags_confirmed_20261128.csv"
OUT = ROOT / "out" / "raw_types"

FILES = {"학습전": [TR / "pred_rawtrain189_base27.jsonl", S / "pred_rawval62_untrained.jsonl"]}
for s in SEEDS:
    FILES[f"A′ s{s}"] = [TR / f"pred_rawtrain189_Aps{s}.jsonl",
                         S / "pred_rawval62_Aprime.jsonl" if s == 42 else (S if s < 45 else S2) / f"pred_rawval62_Aps{s}.jsonl"]
    FILES[f"v32B s{s}"] = [TR / f"pred_rawtrain189_v32Bs{s}.jsonl",
                           S / "pred_rawval62_v32B.jsonl" if s == 42 else (S if s < 45 else S2) / f"pred_rawval62_v32Bs{s}.jsonl"]
TRAIN_ONLY = {"14B 학습전": TR / "pred_rawtrain189_base14.jsonl", "14B v32B s42": TR / "pred_rawtrain189_q14B.jsonl"}
GROUPS = {g: [f"{g} s{s}" for s in SEEDS] for g in ("A′", "v32B")}
BUCKETS = ["유형 1만", "유형 2 ~ 10 포함", "유형 없음", "별칭만(A)"]


def bucket(types):
    t = types.split()
    if not t:
        return "유형 없음"
    if t == ["1"]:
        return "유형 1만"
    if t == ["A"]:
        return "별칭만(A)"
    return "유형 2 ~ 10 포함"


def video(did):
    return did.split("-", 2)[2].rsplit("-", 1)[0]


def sign_p(a, b):
    """양측 정확 부호 검정(McNemar). a = 풀림, b = 퇴보."""
    n = a + b
    if n == 0:
        return 1.0
    k = min(a, b)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def boot_ci(items, vids, fa, fb, n=5000, seed=0):
    """영상 단위 부트스트랩: 정답 수 차이(fa − fb)의 95% 구간."""
    byv = defaultdict(list)
    for d in items:
        byv[vids[d]].append(fa(d) - fb(d))
    keys = list(byv)
    rng = random.Random(seed)
    sums = sorted(sum(sum(byv[rng.choice(keys)]) for _ in keys) for _ in range(n))
    return sums[int(0.025 * n)], sums[int(0.975 * n)]


def main():
    tags = {}
    dup = 0
    with open(TAGS, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["track"] != "노인":
                continue
            k = (r["utterance"].strip(), r["slot"], r["act"])
            if k in tags and tags[k]["types"] != r["types"]:
                dup += 1
            tags[k] = r

    table, order = {}, []
    for name, paths in FILES.items():
        for split, p in zip(("train", "val"), paths):
            for r in load(p):
                did = r["dialogue_id"]
                if did not in table:
                    table[did] = {"row": r, "split": split, "j": {}}
                    order.append(did)
                table[did]["j"][name] = judge(r)
    for name, p in TRAIN_ONLY.items():
        for r in load(p):
            table[r["dialogue_id"]]["j"][name] = judge(r)

    miss = []
    for d in order:
        t = table[d]
        j = t["j"]["학습전"]
        tag = tags.get((t["row"]["utterance"].strip(), j["slot"], j["gold_act"]))
        if tag is None:
            miss.append(d)
            t["types"], t["bucket"] = "", "태그 없음"
        else:
            t["types"], t["bucket"] = tag["types"].strip(), bucket(tag["types"])
    print(f"문항 {len(order)} (train {sum(table[d]['split'] == 'train' for d in order)} / val {sum(table[d]['split'] == 'val' for d in order)}), "
          f"태그 못 찾음 {len(miss)}, 같은 발화에 태그가 다른 경우 {dup}")
    vids = {d: video(d) for d in order}

    ok = lambda d, n: int(table[d]["j"][n]["all"])  # noqa: E731
    mean = lambda d, g: sum(ok(d, n) for n in GROUPS[g]) / len(SEEDS)  # noqa: E731
    result = {}

    def block(label, ids):
        if not ids:
            return
        base = sum(ok(d, "학습전") for d in ids)
        row = {"n": len(ids), "학습전": base}
        line = f"| {label} | {len(ids)} | {base} |"
        for g, ns in GROUPS.items():
            per = [sum(ok(d, n) for d in ids) for n in ns]
            fix = [sum(ok(d, n) and not ok(d, "학습전") for d in ids) for n in ns]
            brk = [sum(ok(d, "학습전") and not ok(d, n) for d in ids) for n in ns]
            lo, hi = boot_ci(ids, vids, lambda d, g=g: mean(d, g), lambda d: ok(d, "학습전"))
            ps = [sign_p(a, b) for a, b in zip(fix, brk)]
            row[g] = {"seed별": per, "평균": round(sum(per) / len(per), 2), "풀림": fix, "퇴보": brk,
                      "차이 95% 구간": [round(lo, 2), round(hi, 2)], "부호검정 p 범위": [round(min(ps), 4), round(max(ps), 4)]}
            line += (f" {sum(per) / len(per):.1f} ({min(per)} ~ {max(per)}) | +{sum(fix) / 7:.1f} / -{sum(brk) / 7:.1f} |"
                     f" [{lo:+.1f}, {hi:+.1f}] | {min(ps):.3f} ~ {max(ps):.3f} |")
        lo, hi = boot_ci(ids, vids, lambda d: mean(d, "v32B"), lambda d: mean(d, "A′"))
        row["v32B − A′ 95% 구간"] = [round(lo, 2), round(hi, 2)]
        line += f" [{lo:+.1f}, {hi:+.1f}] |"
        result[label] = row
        print(line)

    head = ("| 묶음 | 문항 | 학습 전 | A′ 평균(범위) | A′ 풀림/퇴보 | A′ − 학습 전 95% | A′ 부호검정 p |"
            " v3.2 B 평균(범위) | B 풀림/퇴보 | B − 학습 전 95% | B 부호검정 p | B − A′ 95% |")
    sep = "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"

    print("\n## 묶음별 (train + val)\n" + head + "\n" + sep)
    for b in BUCKETS + ["태그 없음"]:
        block(b, [d for d in order if table[d]["bucket"] == b])
    block("합계", order)

    print("\n## 유형 2 ~ 10 포함: split · 정답 라벨별\n" + head + "\n" + sep)
    hard = [d for d in order if table[d]["bucket"] == "유형 2 ~ 10 포함"]
    for sp in ("train", "val"):
        block(f"어려운 묶음 {sp}", [d for d in hard if table[d]["split"] == sp])
    for act in ("INFORM", "UNCERTAIN"):
        block(f"어려운 묶음 정답 {act}", [d for d in hard if table[d]["j"]["학습전"]["gold_act"] == act])

    print("\n## 유형별 (참고, 한 발화가 여러 유형에 들어감)\n" + head + "\n" + sep)
    for ty in ("1", "2", "3", "4", "5", "6", "7", "8", "10", "A"):
        block(f"유형 {ty}", [d for d in order if ty in table[d]["types"].split()])

    print("\n## 14B (train 189만, 참고)")
    tr = [d for d in order if table[d]["split"] == "train"]
    print("| 묶음 | 문항 | 14B 학습 전 | 14B v3.2 B s42 | 27B 학습 전 | 27B v3.2 B s42 |\n|---|---:|---:|---:|---:|---:|")
    for b in BUCKETS + ["합계"]:
        ids = tr if b == "합계" else [d for d in tr if table[d]["bucket"] == b]
        if ids:
            c = [sum(ok(d, n) for d in ids) for n in ("14B 학습전", "14B v32B s42", "학습전", "v32B s42")]
            result[f"14B {b}"] = {"n": len(ids), "정답": c}
            print(f"| {b} | {len(ids)} | " + " | ".join(map(str, c)) + " |")

    names = list(FILES) + list(TRAIN_ONLY)
    with open(OUT / "rawtrainval_type_table.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "split", "types", "묶음", "slot", "gold_act", "utterance", "gold", "학습전 정답",
                    "A′ 맞힌 seed 수(7)", "v32B 맞힌 seed 수(7)"] + [f"{n} 예측" for n in names])
        for d in order:
            t = table[d]
            j0 = t["j"]["학습전"]
            w.writerow([d, t["split"], t["types"], t["bucket"], j0["slot"], j0["gold_act"], t["row"]["utterance"], j0["gold_str"],
                        "O" if j0["all"] else "X", sum(ok(d, n) for n in GROUPS["A′"]), sum(ok(d, n) for n in GROUPS["v32B"])]
                       + [t["j"][n]["pred_str"] if n in t["j"] else "" for n in names])
    json.dump(result, open(OUT / "rawtrainval_type_result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
