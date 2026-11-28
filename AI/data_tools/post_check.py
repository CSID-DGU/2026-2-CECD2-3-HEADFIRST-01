# -*- coding: utf-8 -*-
"""지어내기 사후 검사기: 모델이 낸 값이 발화에 근거가 없으면 UNCERTAIN(재질문)으로 바꾼다.

모델 출력을 고쳐 쓰는 방향은 INFORM → UNCERTAIN 한 가지뿐이다(값을 새로 만들지 않는다).
규칙은 하드 dev 100 · raw val 62 · 학습 데이터만 보고 정했다. 하드 test · raw test에는 고정한 뒤 한 번만 적용한다.

규칙
  P1 전화번호 형식: 010-dddd-dddd가 아니면 UNCERTAIN
  P2 전화번호 자릿수: 발화에서 센 숫자가 7자리 이하이거나, 010으로 시작하는데 11자리가 안 되면 UNCERTAIN (직전 SYSTEM 턴이 복창 확인이면 검사 안 함)
  B1 생년월일 형식: 달력에 없는 날짜면 UNCERTAIN
  B2 생년월일 연도: 발화에 연도도 나이도 말한 흔적이 없으면 UNCERTAIN (직전 SYSTEM 턴이 복창 확인이면 검사 안 함)
  B3 생년월일 월 · 일: 발화에 월과 일을 말한 흔적이 없으면 UNCERTAIN (연도 · 나이만 말한 경우)
  O1 발생일 형식: 달력에 없는 날짜면 UNCERTAIN
  O2 발생일 어림: "사오일", "두세 달", "며칠", "쯤", "무렵" 같은 어림 표현이면 UNCERTAIN

사용
  python -I post_check.py apply --pred pred.jsonl --out pred_checked.jsonl     # 바뀐 건수만 출력(내용은 안 찍음)
  python -I post_check.py eval  --pred pred.jsonl [--show]                    # 정답이 든 파일: 적용 전후 정답 수. --show는 dev 전용
  python -I post_check.py calib --train sft_train.jsonl                       # 학습 데이터에서 규칙별 오탐 · 적중 건수
"""
import argparse
import datetime
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

DIGIT = {"공": "0", "영": "0", "빵": "0", "땡": "0", "일": "1", "이": "2", "삼": "3", "사": "4", "오": "5", "육": "6", "륙": "6",
         "칠": "7", "팔": "8", "구": "9"}
NATIVE = {"하나": "1", "다섯": "5", "여섯": "6", "일곱": "7", "여덟": "8", "아홉": "9", "둘": "2", "셋": "3", "넷": "4"}
COUNT = {"두": 2, "세": 3, "네": 4, "2": 2, "3": 3, "4": 4}
TENS = "스물|서른|마흔|쉰|예순|일흔|여든|아흔"
# 숫자 글자가 들어 있지만 숫자가 아닌 말. 지우고 센다.
# 원칙: 헷갈리면 숫자로 센다. 많이 세면 '바꾸지 않는' 쪽으로만 틀리므로 멀쩡한 답을 지우지 않는다.
NOT_NUM = ["이거", "이게", "이건", "이런", "이제", "이쪽", "이름", "이번", "이상", "번호", "전화",
           "일단", "제일", "매일", "생일", "오늘", "오전", "오후", "사람", "사실", "구청", "영감", "삼촌"]
_DCH = "공영빵땡일이삼사오육륙칠팔구0-9"
# 숫자 글자 뒤가 아닌 곳의 '이에요/이요…'는 말끝이므로 지운다(숫자 뒤의 '이'는 숫자 2일 수 있어 남긴다)
COPULA = re.compile(rf"(?<![{_DCH}])이(에요|예요|어요|요|고요|고|야|여|라|지|다|네|랑|나)")
PLACE = re.compile(r"([일이삼사오육륙칠팔구])?천(?:([일이삼사오육륙칠팔구])?백)?(?:([일이삼사오육륙칠팔구])?십)?([일이삼사오육륙칠팔구])?")


def _expand_place(m):
    """'이천팔' → 2008 (전화번호를 네 자리 수로 읽는 말투)"""
    th, hu, te, on = m.group(1), m.group(2), m.group(3), m.group(4)
    full = m.group(0)
    d = [DIGIT.get(th, "1"), DIGIT[hu] if hu else ("1" if "백" in full else "0"),
         DIGIT[te] if te else ("1" if "십" in full else "0"), DIGIT[on] if on else "0"]
    return "".join(d)


def spoken_digits(utt):
    """발화에서 낱자로 읽은 숫자를 순서대로 이어 붙인다. 'X 두 개' · 'X 두 번' · 'X 셋이요'는 X를 그 수만큼."""
    s = utt
    for w in NOT_NUM:
        s = s.replace(w, " ")
    s = COPULA.sub(" ", s)
    s = PLACE.sub(lambda m: _expand_place(m) if "천" in m.group(0) else m.group(0), s)
    # 반복 표시를 숫자로 바꾸기 전에 달아 둔다('네' · '두' · '셋'이 숫자로 바뀌지 않게)
    s = re.sub(r"\s*(두|세|네)\s*(개|번)", lambda m: f"<x{COUNT[m.group(1)]}>", s)
    s = re.sub(rf"(?<=[{_DCH}])\s*([234])\s*개", lambda m: f"<x{m.group(1)}>", s)
    s = re.sub(rf"(?<=[{_DCH}])\s+(둘|셋|넷)(?=이요|이에요|이야|입니다|요|\s*$)",
               lambda m: f"<x{ {'둘': 2, '셋': 3, '넷': 4}[m.group(1)] }>", s)
    for k, v in NATIVE.items():
        s = s.replace(k, v)
    s = "".join(DIGIT.get(c, c) for c in s)
    s = re.sub(r"(\d)<x(\d)>", lambda m: m.group(1) * int(m.group(2)), s)
    s = re.sub(r"<x\d>", "", s)
    return re.sub(r"\D", "", s)


def confirm_context(history):
    """직전 SYSTEM 턴이 복창 확인('…맞으세요?')이면 발화가 값 일부만 고쳐 말해도 정답일 수 있다."""
    for h in reversed(history or []):
        if h.startswith("SYSTEM"):
            return ("맞으" in h) or bool(re.search(r"\d{3,}", h))
    return False


def valid_date(v):
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})( \(음력\))?", v or "")
    if not m:
        return False
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if m.group(4):  # 음력은 30일까지만 확인
        return 1 <= mo <= 12 and 1 <= d <= 30
    try:
        datetime.date(y, mo, d)
        return True
    except ValueError:
        return False


NUMCH = "0-9공영일이삼사오육륙칠팔구십백천"
YEAR_RE = re.compile(rf"[{NUMCH}]\s*년")          # 사삼년, 천구백사십삼년, 56년, 오십육년생
MONTH_RE = re.compile(r"월|달|동짓|섣")
DAY_RE = re.compile(r"일|날|하루|이틀|사흘|나흘|닷새|엿새|이레|여드레|아흐레|열흘|스무|보름|그믐|초")
AGE_RE = re.compile(rf"({TENS}|[{NUMCH}]\s*(살|세|세[가-힣]?)|먹었|나이|올해\s*[{NUMCH}]|띠)")
# 어림: 이웃한 두 수를 겹쳐 말함(사오일, 두세 달), 며칠 · 몇 주, 쯤 · 무렵 · 인가
APPROX_RE = re.compile(rf"((?<![{_DCH}])(일이|이삼|삼사|사오|오륙|오육|육칠|칠팔|팔구)\s*(일|주|달|개월|년)|두세|서너|너댓|네댓|대여섯|두어|"
                       r"며칠|몇\s*(일|주|달|년)|쯤|무렵|즈음|언젠가|얼마\s*전|인가|던가|가량|남짓)")
EXACT_DAY_RE = re.compile(r"월\s*\S{1,4}일|어제|그저께|그제|오늘|엊그제")


def approx_only(utt):
    """어림 표현이 있고, 그 뒤에 날짜를 딱 집어 다시 말하지 않았을 때만 True"""
    last = None
    for last in APPROX_RE.finditer(utt):
        pass
    return bool(last) and not EXACT_DAY_RE.search(utt[last.end():])


def year_spoken(utt):
    if YEAR_RE.search(utt) or AGE_RE.search(utt):   # 연도를 말했거나, 나이를 말해 연도를 셈할 수 있음
        return True
    return len(spoken_digits(utt)) >= 6      # 생년월일을 숫자열(6자리 이상)로 읽은 경우


def month_day_spoken(utt):
    """월과 일을 둘 다 말했거나, 숫자열(6자리 이상)로 읽었으면 True"""
    return bool(MONTH_RE.search(utt) and DAY_RE.search(utt)) or len(spoken_digits(utt)) >= 6


def check(slot, value, utt, history=None):
    """INFORM 값 하나를 검사. 문제 없으면 None, 있으면 규칙 이름."""
    if slot == "phone":
        if not re.fullmatch(r"010-\d{4}-\d{4}", value or ""):
            return "P1"
        if not confirm_context(history):
            d = spoken_digits(utt)
            # 7자리 이하이거나, 010으로 시작하는데 11자리가 안 되면 모자란 번호.
            # 010 없이 8자리를 말한 것(학습 데이터에서 INFORM)은 통과
            if len(d) <= 7 or (len(d) < 11 and d.startswith("010")):
                return "P2"
    elif slot == "birth_date":
        if not valid_date(value):
            return "B1"
        if not confirm_context(history):
            if not year_spoken(utt):
                return "B2"
            if not month_day_spoken(utt):
                return "B3"
    elif slot == "occurred_date":
        if not valid_date(value):
            return "O1"
        if approx_only(utt):
            return "O2"
    return None


def fix_pred(pred, utt, history=None, rules=None):
    """pred(JSON 문자열 또는 dict) → (고친 dict 또는 None, 적용된 규칙 목록)"""
    try:
        obj = json.loads(pred) if isinstance(pred, str) else json.loads(json.dumps(pred))
        acts = obj["actions"]
    except Exception:
        return None, []
    hit = []
    for a in acts:
        if a.get("act") != "INFORM":
            continue
        vals = a.get("canonical_values") or a.get("values") or [""]
        r = check(a.get("slot"), vals[0], utt, history)
        if r and (rules is None or r in rules):
            a["act"], a["values"], a["canonical_values"] = "UNCERTAIN", [], []
            hit.append(r)
    return obj, hit


def load(path):
    return [json.loads(l) for l in Path(path).open(encoding="utf-8") if l.strip()]


def is_test(path):
    p = str(path).replace("\\", "/").lower()
    return "test" in p or "raw62" in p


def cmd_apply(args):
    rows, c, n = load(args.pred), Counter(), 0
    rules = set(args.rules.split(",")) if args.rules else None
    with open(args.out, "w", encoding="utf-8") as f:
        for r in rows:
            obj, hit = fix_pred(r.get("pred"), r["utterance"], r.get("history"), rules)
            if hit:
                r["pred_before_check"] = r["pred"]
                r["pred"] = json.dumps(obj, ensure_ascii=False)
                r["post_check"] = hit
                n += 1
                c.update(hit)
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)}문제 중 {n}문제를 UNCERTAIN으로 바꿈. 규칙별: {dict(sorted(c.items()))} → {args.out}")


def cmd_eval(args):
    from score_hard import judge
    if args.show and is_test(args.pred):
        sys.exit("--show는 dev · val 파일에서만 쓴다(test 내용은 출력하지 않는다).")
    rules = set(args.rules.split(",")) if args.rules else None
    rows = load(args.pred)
    before = after = 0
    kinds, by_rule = Counter(), Counter()
    for r in rows:
        j0 = judge(r)
        obj, hit = fix_pred(r.get("pred"), r["utterance"], r.get("history"), rules)
        r2 = dict(r)
        if hit:
            r2["pred"] = json.dumps(obj, ensure_ascii=False)
        j1 = judge(r2)
        before += j0["all"]
        after += j1["all"]
        if hit:
            k = "고침(오답 → 정답)" if (not j0["all"] and j1["all"]) else "망침(정답 → 오답)" if (j0["all"] and not j1["all"]) \
                else "오답 그대로(값 지어내기 → 재질문)" if j0["gold_act"] == "UNCERTAIN" or not j0["value"] else "오답 그대로"
            kinds[k] += 1
            for h in hit:
                by_rule[(h, k)] += 1
            if args.show:
                print(f"  [{','.join(hit)}] {k} | {r['dialogue_id']} | {r['utterance'][:60]} | 정답 {j0['gold_str']} | 전 {j0['pred_str']}")
    print(f"{Path(args.pred).name}: n={len(rows)} 정답 수 {before} → {after} ({after - before:+d}) | "
          + " / ".join(f"{k} {v}" for k, v in sorted(kinds.items())) + (" | 규칙별 " + ", ".join(f"{h}:{k[:2]} {v}" for (h, k), v in sorted(by_rule.items())) if by_rule else ""))


def cmd_calib(args):
    """학습 데이터의 정답으로 규칙을 점검: 정답 INFORM에 규칙이 걸리면 오탐, 정답 UNCERTAIN 발화를 INFORM이라 가정했을 때 걸리면 적중."""
    from template_tools import load_sft
    fp, tp, tot_i, tot_u = Counter(), Counter(), Counter(), Counter()
    ex = {}
    for it in load_sft(args.train):
        hist = [h for h in it["history"].split("\n") if h.startswith(("SYSTEM", "USER"))]
        for a in it["actions"]:
            slot = a.get("slot")
            if slot not in ("phone", "birth_date", "occurred_date"):
                continue
            if a["act"] == "INFORM":
                tot_i[slot] += 1
                r = check(slot, (a.get("canonical_values") or [""])[0], it["utt"], hist)
                if r:
                    fp[r] += 1
                    ex.setdefault(("오탐", r), []).append(it["utt"])
            else:
                tot_u[slot] += 1
                dummy = "010-0000-0000" if slot == "phone" else "2000-01-01"
                r = check(slot, dummy, it["utt"], hist)
                if r:
                    tp[r] += 1
    print(f"정답 INFORM {dict(tot_i)} 중 규칙에 걸림(오탐): {dict(sorted(fp.items()))}")
    print(f"정답 UNCERTAIN {dict(tot_u)} 중 규칙에 걸림(적중): {dict(sorted(tp.items()))}")
    for (k, r), us in sorted(ex.items()):
        print(f"\n[{k} {r}] {len(us)}건, 앞 {args.n}건")
        for u in us[:args.n]:
            print("  ", u[:90], "| 센 숫자", spoken_digits(u))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("apply"); p.add_argument("--pred", required=True); p.add_argument("--out", required=True)
    p.add_argument("--rules"); p.set_defaults(fn=cmd_apply)
    p = sub.add_parser("eval"); p.add_argument("--pred", required=True); p.add_argument("--show", action="store_true")
    p.add_argument("--rules"); p.set_defaults(fn=cmd_eval)
    p = sub.add_parser("calib"); p.add_argument("--train", required=True); p.add_argument("-n", type=int, default=8)
    p.set_defaults(fn=cmd_calib)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
