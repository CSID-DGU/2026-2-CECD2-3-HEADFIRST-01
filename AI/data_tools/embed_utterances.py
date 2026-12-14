# -*- coding: utf-8 -*-
"""작업 6 준비: 학습셋 · 노인 raw(train+val) · 하드 dev의 발화를 임베딩해 npz로 저장. test 발화는 넣지 않는다.

  C:/Users/user/anaconda3/envs/capstone2/python.exe embed_utterances.py
"""
import json
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

from template_tools import cell_of, load_dialogues, load_sft

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out/analysis_20261201"
KAKAO = Path.home() / "Documents/카카오톡 받은 파일"
RAW = ROOT / "out/raw_release_노인_20261021"
REPO = "intfloat/multilingual-e5-base"

# raw 영상 id는 eval_turns(전체)에서 dialogue_id로 찾되, train · val 파일에 있는 것만 쓴다
video = {}
for line in open(RAW / "raw_노인_eval_turns.jsonl", encoding="utf-8"):
    r = json.loads(line)
    video[r["utterance"]] = r["source"]["video_id"]
test_utts = {x["utt"] for x in load_sft(RAW / "raw_노인_test.jsonl")}

rows = []  # (그룹, 발화, 슬롯, 라벨, 묶음 id)
for g, p in (("v3", KAKAO / "v3_trainset/sft_train_v3.jsonl"), ("v3.1", KAKAO / "v31_trainset/sft_train_v3_1.jsonl"),
             ("v3.2A", ROOT / "out/v32_release_20261119/sft_train_v3_2_A.jsonl"),
             ("v3.2B", ROOT / "out/v32_release_20261119/sft_train_v3_2_B.jsonl")):
    for i, x in enumerate(load_sft(p)):
        rows.append((g, x["utt"], *cell_of(x), f"{g}#{i}"))
n_skip = 0
for part in ("train", "val"):
    for x in load_sft(RAW / f"raw_노인_{part}.jsonl"):
        if x["utt"] in test_utts:
            n_skip += 1
        rows.append(("raw", x["utt"], *cell_of(x), video[x["utt"]]))
for x in load_dialogues(ROOT / "hardset/hard_dev.json"):
    rows.append(("hard_dev", x["utt"], *cell_of(x), x["id"]))
print("raw train+val 중 test와 같은 문장(같은 말일 뿐 다른 발화):", n_skip)
g = np.array([r[0] for r in rows])
print({k: int((g == k).sum()) for k in dict.fromkeys(g)})

texts = list(dict.fromkeys(r[1] for r in rows))
print("서로 다른 발화", len(texts))
tok = Tokenizer.from_file(hf_hub_download(REPO, "onnx/tokenizer.json"))
tok.enable_truncation(256)
tok.enable_padding(pad_id=1, pad_token="<pad>")
sess = ort.InferenceSession(hf_hub_download(REPO, "onnx/model.onnx"), providers=["CPUExecutionProvider"])
need = {i.name for i in sess.get_inputs()}
order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
emb = np.zeros((len(texts), 768), np.float32)
t = time.time()
for s in range(0, len(order), 64):
    idx = order[s:s + 64]
    enc = tok.encode_batch(["query: " + texts[i] for i in idx])
    ids = np.array([e.ids for e in enc], np.int64)
    mask = np.array([e.attention_mask for e in enc], np.int64)
    feed = {"input_ids": ids, "attention_mask": mask}
    if "token_type_ids" in need:
        feed["token_type_ids"] = np.zeros_like(ids)
    h = sess.run(None, feed)[0]
    v = (h * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
    emb[idx] = v / np.linalg.norm(v, axis=1, keepdims=True)
print("임베딩", emb.shape, f"{time.time() - t:.0f}초")
pos = {u: i for i, u in enumerate(texts)}
np.savez(OUT / "emb.npz", emb=emb, idx=np.array([pos[r[1]] for r in rows]), group=g, slot=np.array([r[2] for r in rows]),
         act=np.array([r[3] for r in rows]), key=np.array([r[4] for r in rows]), length=np.array([len(r[1]) for r in rows]))
q = [pos["네 오이년생입니다"]] if "네 오이년생입니다" in pos else [0]
print("점검(가장 가까운 문장):", texts[q[0]], "→", [texts[i] for i in np.argsort(-emb @ emb[q[0]])[1:4]])
