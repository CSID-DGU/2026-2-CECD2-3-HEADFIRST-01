"""seed 반복 결과(seed 42~48)를 문항별로 모아 보는 표. 하드 dev 100과 raw val 62만 읽는다(test 예측 파일은 받지 않음).

  python -I seed_dev_table.py
출력: hardset/dev_seed_table.csv, out/raw_types/rawval_seed_table.csv + 화면에 건수 요약
"""
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from score_hard import judge, load  # noqa: E402

H = ROOT / "hardset"
S = H / "results_20261120_seeds" / "seeds_results_20261120"
S2 = H / "results_20261124_seeds" / "seeds2_results_20261124"
NEW = (45, 46, 47, 48)
DEV = {
    "학습전": H / "results_20261118/hardset_results_20261118/dev/pred_dev_untrained.jsonl",
    "A′ s42": H / "results_20261118/hardset_results_20261118/dev/pred_dev_Aprime.jsonl",
    "A′ s43": S / "dev/pred_dev_Aps43.jsonl",
    "A′ s44": S / "dev/pred_dev_Aps44.jsonl",
    "A′ s42(H200)": S / "dev/pred_dev_Ap42h.jsonl",
    "v32A s42": H / "results_20261119/v32_results_20261119/dev/pred_dev_v32A.jsonl",
    "v32A s43": S / "dev/pred_dev_v32As43.jsonl",
    "v32A s44": S / "dev/pred_dev_v32As44.jsonl",
    "v32B s42": H / "results_20261119/v32_results_20261119/dev/pred_dev_v32B.jsonl",
    "v32B s43": S / "dev/pred_dev_v32Bs43.jsonl",
    "v32B s44": S / "dev/pred_dev_v32Bs44.jsonl",
}
VAL = {
    "학습전": S / "rawval62/pred_rawval62_untrained.jsonl",
    "A′ s42": S / "rawval62/pred_rawval62_Aprime.jsonl",
    "A′ s43": S / "rawval62/pred_rawval62_Aps43.jsonl",
    "A′ s44": S / "rawval62/pred_rawval62_Aps44.jsonl",
    "A′ s42(H200)": S / "rawval62/pred_rawval62_Ap42h.jsonl",
    "v32A s42": S / "rawval62/pred_rawval62_v32A.jsonl",
    "v32A s43": S / "rawval62/pred_rawval62_v32As43.jsonl",
    "v32A s44": S / "rawval62/pred_rawval62_v32As44.jsonl",
    "v32B s42": S / "rawval62/pred_rawval62_v32B.jsonl",
    "v32B s43": S / "rawval62/pred_rawval62_v32Bs43.jsonl",
    "v32B s44": S / "rawval62/pred_rawval62_v32Bs44.jsonl",
}
for _lab, _pre in (("A′", "Aps"), ("v32A", "v32As"), ("v32B", "v32Bs")):
    for _s in NEW:
        DEV[f"{_lab} s{_s}"] = S2 / f"dev/pred_dev_{_pre}{_s}.jsonl"
        VAL[f"{_lab} s{_s}"] = S2 / f"rawval62/pred_rawval62_{_pre}{_s}.jsonl"
SEEDS = (42, 43, 44) + NEW
GROUPS = {g: [f"{g} s{x}" for x in SEEDS] for g in ("A′", "v32A", "v32B")}
NS = len(SEEDS)


def collect(files):
    table, order = {}, []
    for name, path in files.items():
        for r in load(path):
            did = r["dialogue_id"]
            if did not in table:
                table[did] = {"row": r, "j": {}}
                order.append(did)
            table[did]["j"][name] = judge(r)
    return table, order


def write(table, order, files, out, typed):
    names = list(files)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "type", "slot", "gold_act", "utterance", "gold"] + [f"{n} 정답" for n in names]
                   + [f"{g} 맞힌 seed 수({NS})" for g in GROUPS] + [f"{n} 예측" for n in names])
        for did in order:
            t = table[did]
            j0 = next(iter(t["j"].values()))
            cat = (t["row"].get("category") or [""])[0] if typed else t["row"].get("pattern", "")
            w.writerow([did, cat, j0["slot"], j0["gold_act"], t["row"]["utterance"], j0["gold_str"]]
                       + ["O" if t["j"][n]["all"] else "X" for n in names]
                       + [sum(t["j"][n]["all"] for n in GROUPS[g]) for g in GROUPS]
                       + [t["j"][n]["pred_str"] for n in names])


def summary(table, order, files, typed, label):
    names = list(files)
    print(f"\n## {label} (n={len(order)})")
    print("정답 수: " + " / ".join(f"{n} {sum(table[d]['j'][n]['all'] for d in order)}" for n in names))
    for g, ns in GROUPS.items():
        c = Counter(sum(table[d]["j"][n]["all"] for n in ns) for d in order)
        print(f"- {g}: seed {NS}개 모두 맞힘 {c[NS]} / 일부 {sum(c[i] for i in range(1, NS))} / 모두 틀림 {c[0]}")
    if typed:
        types = sorted({(table[d]["row"].get("category") or [""])[0] for d in order}, key=lambda s: int(s.split()[0]))
        print("\n| 유형 | n | " + " | ".join(names) + " |")
        print("|---|---:|" + "---:|" * len(names))
        for ty in types:
            ids = [d for d in order if (table[d]["row"].get("category") or [""])[0] == ty]
            print(f"| {ty} | {len(ids)} | " + " | ".join(str(sum(table[d]["j"][n]["all"] for d in ids)) for n in names) + " |")


def main():
    dev, dorder = collect(DEV)
    write(dev, dorder, DEV, H / "dev_seed_table.csv", True)
    summary(dev, dorder, DEV, True, "하드 dev 100")

    print("\n### dev: A′ seed 42가 틀린 17건이 조건별 seed 중 몇 번 맞았나")
    for d in dorder:
        if not dev[d]["j"]["A′ s42"]["all"]:
            print(f"- {d}: " + " · ".join(f"{g} {sum(dev[d]['j'][n]['all'] for n in ns)}/{NS}" for g, ns in GROUPS.items()))

    print("\n### dev: v3.2 seed 전부가 틀린 문항")
    for g in ("v32A", "v32B"):
        ids = [d for d in dorder if not any(dev[d]["j"][n]["all"] for n in GROUPS[g])]
        print(f"- {g}: {len(ids)}건 {ids}")

    print("\n### dev: 생년월일 정답이 UNCERTAIN인데 날짜 값을 낸 건수(연도 등을 채움)")
    bu = [d for d in dorder if dev[d]["j"]["A′ s42"]["slot"] == "birth_date" and dev[d]["j"]["A′ s42"]["gold_act"] == "UNCERTAIN"]
    print(f"문항 수 {len(bu)}")
    for n in DEV:
        bad = [d for d in bu if "birth_date|INFORM" in dev[d]["j"][n]["pred_str"]]
        print(f"- {n}: {len(bad)}건 {bad}")

    val, vorder = collect(VAL)
    out = ROOT / "out" / "raw_types" / "rawval_seed_table.csv"
    write(val, vorder, VAL, out, False)
    summary(val, vorder, VAL, False, "raw val 62")
    bu = [d for d in vorder if val[d]["j"]["A′ s42"]["slot"] == "birth_date" and val[d]["j"]["A′ s42"]["gold_act"] == "UNCERTAIN"]
    print(f"\n### raw val: 생년월일 UNCERTAIN {len(bu)}문항 중 날짜 값을 낸 건수")
    for n in VAL:
        bad = [d for d in bu if "birth_date|INFORM" in val[d]["j"][n]["pred_str"]]
        print(f"- {n}: {len(bad)}건")
    print("\n### raw val: 조건별 seed 전부가 틀린 문항 수")
    for g, ns in GROUPS.items():
        ids = [d for d in vorder if not any(val[d]["j"][n]["all"] for n in ns)]
        print(f"- {g}: {len(ids)}건")


if __name__ == "__main__":
    main()
