"""2028학년도 부산·울산·경남 대학의 학생부교과 점수 계산(univ2028.py에 이어서). 원문은 각 대학 「2028학년도 대학입학전형 시행계획」.

계산하는 곳(점수표와 산출식이 원문에 있음): 국립창원대·동아대·울산대·경성대·동의대·경남대·신라대·동서대·부산외국어대·창신대
평균 등급만 보이는 곳(점수표나 산출식이 원문에 없음): 국립부경대·국립한국해양대·인제대·고신대·동명대·가야대·부산가톨릭대·부산장신대·영산대

상위 몇 과목을 쓰는 대학은 아직 과목 수가 모자라면 지금 있는 과목으로만 평균을 낸다. 원문대로 모자란 자리를 5등급으로 채우면
고1·2 학생의 점수가 실제보다 훨씬 낮게 보이기 때문이다. 이 사실은 결과의 notes에 적는다.
한 대학 안에서 전형마다 점수가 다르면 cells에 전형 이름(admissions.RULES의 name)별로 표에 보일 값을 넣는다.
"""
from __future__ import annotations

from fractions import Fraction

import univ2028 as U

rnd, wavg = U.rnd, U.wavg
MAIN = U.AREAS
G2A = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5}
HIST = "한국사는 사회 교과로 넣었습니다."
NOROUND = "반올림 규칙은 원문에 없어 소수 둘째 자리까지 보입니다."


def _g(R):
    """국·수·영·사·과에서 석차등급이 있는 과목."""
    return [s for s in R if s["area"] and s["grade"]]


def _sf(s):
    """사회·과학 융합선택."""
    return s["area"] in ("사회", "과학") and s["kind"] == "융합"


def _top(xs, n, key=lambda s: s["grade"]):
    return sorted(xs, key=lambda s: (key(s), -s["credits"]))[:n]


def _mean(xs, val):
    """이수학점을 곱하지 않은 평균."""
    return Fraction(sum(Fraction(val(s)) for s in xs), len(xs)) if xs else None


def _each(xs, n):
    """국어·수학·영어·(사회와 과학을 합쳐서) 교과마다 상위 n과목. → (고른 과목, 모자란 교과 이름)."""
    use, miss = [], []
    for name, areas in (("국어", ("국어",)), ("수학", ("수학",)), ("영어", ("영어",)), ("사회·과학", ("사회", "과학"))):
        got = _top([s for s in xs if s["area"] in areas], n)
        use += got
        if len(got) < n:
            miss.append(name)
    return use, miss


def _less(n, use, fill=True):
    """과목 수가 모자랄 때의 알림."""
    if len(use) >= n:
        return []
    return [f"아직 {len(use)}과목이라 지금 있는 과목으로만 평균을 냈습니다. 반영 과목은 {n}과목입니다."
            + (" 지원할 때까지 모자라면 대학은 모자란 과목을 5등급으로 채웁니다." if fill else "")]


def _cnt(use, n=None):
    return ("반영 과목", f"{len(use)}과목" + (f"(상위 {n}과목 반영)" if n else f" {sum(s['credits'] for s in use)}학점"))


def _cell(score, mx):
    return f"{score:.2f} / {mx:g}"


def _also(name, score, mx):
    """같은 전형 줄에 식이 다른 모집단위가 있으면 그 점수를 아래에 적는다."""
    return f"<br><span class='na'>{name} {_cell(score, mx)}</span>"


# ---------- 점수를 계산하는 대학 ----------

CW = {1: 1000, 2: 977, 3: 925, 4: 848, 5: 750}


def changwon(R):
    """국립창원대: 1학년 국·수·영·사·과, 2~3학년은 계열별 교과 전 과목. 등급점수 × 이수단위 평균. 등급 없는 과목은 성취도 상위 3과목."""
    def pick(late):
        xs = [s for s in R if s["area"] and (s["year"] == 1 or s["area"] in late)]
        g = [s for s in xs if s["grade"]]
        # 과학탐구실험은 성취도가 3단계라 5단계 환산표에 넣지 않는다
        free = [s for s in xs if not s["grade"] and s["ach"] and not s["subject"].startswith("과학탐구실험")]
        # A·B는 이수단위가 큰 것, C 이하는 작은 것부터
        free.sort(key=lambda s: (G2A[s["ach"]], -s["credits"] if s["ach"] in "AB" else s["credits"]))
        return g, free[:3]

    def score(g, f):
        return rnd(wavg(g + f, lambda s: CW[s["grade"] or G2A[s["ach"]]]), 2)
    lines, used, vals = [], [], {}
    for name, late in (("인문사회·예체능", ("국어", "수학", "영어", "사회")), ("자연", ("국어", "수학", "영어", "과학")), ("사림아너스학부", MAIN)):
        g, f = pick(late)
        if not g:
            return None
        vals[name] = score(g, f)
        used = g + f
        lines.append((name, f"{vals[name]}/1000 ({len(g)}과목" + (f", 석차등급 없는 과목 {len(f)}개" if f else "") + ")"))
    two = f"인문 {vals['인문사회·예체능']}<br>자연 {vals['자연']}<br><span class='na'>/ 1000</span>"
    r = U._res("국립창원대", "학업성적우수자·글로컬인재·지역인재(교과 100%)", "score", "국립창원대 2028 대학입학전형 시행계획 20~21쪽", None, 1000, lines,
               ["1학년은 다섯 교과를 모두, 2~3학년은 계열에 따라 사회나 과학을 뺀 네 교과를 반영합니다(사림아너스학부는 다섯 교과).",
                "석차등급이 없는 융합선택 과목은 성취도(A 1등급~E 5등급)가 좋은 3과목까지 넣었습니다. 과학탐구실험은 성취도가 3단계라 뺐습니다.",
                "원문의 '진로선택 상위 3과목(A 1등급, B 4등급, C 이하 5등급)'은 석차등급이 없는 경우로 보고, 석차등급이 있는 진로선택은 석차등급으로 넣었습니다.",
                HIST, "창원캠퍼스 기준입니다."], used)
    r["cells"] = {"학업성적우수자전형": two, "글로컬인재전형": two,
                  "지역인재전형(교과)": f"사림 {vals['사림아너스학부']}<br>자연 {vals['자연']}<br><span class='na'>/ 1000</span>"}
    return r


DA = {1: 10, 2: 8, 3: 6, 4: 4, 5: 0}
DA_MED = {1: Fraction(100), 2: Fraction(199, 2), 3: Fraction(98), 4: Fraction(80), 5: Fraction(60)}


def donga(R):
    """동아대: 880 + (등급점수 × 이수단위 평균) × 12. 교과성적우수자는 교과별 3과목, 지역인재교과는 상위 12과목, 교과진로우수자는 성취도 상위 12과목."""
    sel = lambda s: s["kind"] in ("진로", "융합")  # noqa: E731
    val = lambda s: G2A[s["ach"]] if sel(s) else s["grade"]  # noqa: E731
    xs = [s for s in R if s["area"] and not _sf(s) and (s["ach"] if sel(s) else s["grade"])]

    def pick(pool, n, most):
        """진로·융합선택은 most과목까지만."""
        out = []
        for s in _top(pool, len(pool), val):
            if len(out) < n and not (sel(s) and sum(map(sel, out)) >= most):
                out.append(s)
        return out
    a, miss = [], []
    for name, areas in (("국어", ("국어",)), ("영어", ("영어",)), ("수학", ("수학",)), ("사회·과학", ("사회", "과학"))):
        got = pick([s for s in xs if s["area"] in areas], 3, 1)
        a += got
        if len(got) < 3:
            miss.append(name)
    if not a:
        return None
    b = pick(xs, 12, 4)
    c = _top([s for s in R if s["area"] and not _sf(s) and s["ach"]], 12, lambda s: G2A[s["ach"]])
    pt = lambda use, v: rnd(880 + wavg(use, lambda s: DA[v(s)]) * 12, 2)  # noqa: E731
    sa, sb = pt(a, val), pt(b, val)
    parts = [("교과성적우수자(교과별 상위 3과목)", f"{sa}/1000 ({len(a)}과목)"), ("지역인재교과(상위 12과목)", f"{sb}/1000 ({len(b)}과목)")]
    if c:
        parts.append(("교과진로우수자(성취도 상위 12과목)", f"{pt(c, lambda s: G2A[s['ach']])}/1000 ({len(c)}과목)"))
    med, no = Fraction(0), []
    for area, w in (("국어", Fraction(16, 10)), ("영어", Fraction(16, 10)), ("수학", Fraction(24, 10)), ("과학", Fraction(24, 10))):
        m = [s for s in _g(R) if s["area"] == area and not _sf(s)]
        if not m:
            no.append(area)
        else:
            med += wavg(m, lambda s: DA_MED[s["grade"]]) * w
    parts.append(("의예과 지역인재교과(국·영·수·과 전 과목)", f"{rnd(med, 2)}/800" if not no else f"아직 {', '.join(no)} 성적이 없어 계산하지 않았습니다"))
    notes = ["1,000점 가운데 880점은 기본점수입니다. 그래서 점수 차이가 작게 보입니다.",
             "공통·일반선택은 석차등급, 진로·융합선택은 성취도(A 1등급~E 5등급)를 씁니다. 사회·과학 융합선택은 뺍니다.",
             "진로·융합선택은 교과성적우수자에서 교과마다 1과목, 지역인재교과에서 모두 4과목까지만 넣었습니다.",
             "과목은 등급이 좋은 순으로 고르고, 같으면 이수학점이 많은 과목을 골랐습니다(고르는 순서는 원문에 없음).",
             "교과진로우수자는 교과 80 + 서류 20, 의예과는 교과 80 + 서류 20이고 서류는 계산하지 않습니다.", HIST, NOROUND]
    if miss:
        notes.insert(0, f"아직 3과목이 안 되는 교과({', '.join(miss)})가 있어 지금 있는 과목으로만 평균을 냈습니다.")
    r = U._res("동아대", "교과성적우수자(교과 100%)", "score", "동아대 2028 대학입학전형 시행계획 '학교생활기록부 세부 반영방법'", sa, 1000, parts, notes, a)
    r["cells"] = {"교과성적우수자·교과진로우수자전형": _cell(sa, 1000), "지역인재교과전형": _cell(sb, 1000) + (_also("의예", rnd(med, 2), 800) if not no else "")}
    return r


def ulsan(R):
    """울산대: 석차등급 800 − 700 × ((평균 − 1) / 4)² + 융합선택 2과목(성취도) 100. 교과별 상위 3과목, 간호학과는 전 과목 이수학점 가중."""
    base = [s for s in _g(R) if s["kind"] != "융합"]
    pool = [s for s in base if s["credits"] > 1]
    use, miss = _each(pool, 3)
    if not use:
        return None

    def main(avg):
        return 800 - 700 * ((avg - 1) / 4) ** 2
    pts = {"A": 50, "B": 50, "C": 49, "D": 48, "E": 48}
    fus = sorted((s for s in R if s["area"] and s["kind"] == "융합" and s["ach"]), key=lambda s: -pts[s["ach"]])[:2]

    def fused(left):
        """융합선택 2과목 점수. 모자라면 반영하지 않은 과목 가운데 등급이 좋은 것으로 채운다."""
        more = _top(left, 2 - len(fus))
        got = [pts[s["ach"]] for s in fus] + [50 if s["grade"] <= 2 else 49 if s["grade"] == 3 else 48 for s in more]
        return (sum(got), len(more)) if len(got) == 2 else (None, len(more))
    m = _mean(use, lambda s: s["grade"])
    f, sub = fused([s for s in pool if s not in use])
    n_avg = wavg(base, lambda s: s["grade"])
    src = "울산대 2028 대학입학전형 시행계획 19~20쪽"
    parts = [("석차등급 점수", f"{rnd(main(m), 2)}/800 (교과별 상위 3과목 평균 {rnd(m, 2)}등급, {len(use)}과목)"),
             ("융합선택 점수", f"{f}/100" + (f" (다른 과목으로 채운 {sub}과목 포함)" if sub else "") if f is not None else "아직 2과목이 안 되어 계산하지 않았습니다"),
             ("간호학과 석차등급 점수", f"{rnd(main(n_avg), 2)}/800 (전 과목 이수학점 가중 평균 {rnd(n_avg, 2)}등급, {len(base)}과목)")]
    notes = ["출결 100점은 빼고 900점 만점으로 보입니다.",
             "융합선택 배점표가 원문에 'A~B 50점, B~C 49점, D 48점'으로 적혀 있어 B가 겹칩니다. A·B는 50점, C는 49점, D·E는 48점으로 계산했습니다. 과목당 2점 안에서 달라질 수 있습니다.",
             "융합선택이 없으면 원문대로 반영하지 않은 과목 가운데 등급이 좋은 과목을 넣습니다. 1과목만 있을 때도 같은 방법으로 채웠습니다.",
             "사회와 과학은 합쳐서 3과목이고, 1학점 과목은 뺍니다. " + HIST, NOROUND]
    if miss:
        notes.insert(0, f"아직 3과목이 안 되는 교과({', '.join(miss)})가 있어 지금 있는 과목으로만 평균을 냈습니다.")
    r = U._res("울산대", "일반교과·지역교과(교과 90% + 출결 10%)", "part" if f is None else "score", src,
               None if f is None else rnd(main(m) + f, 2), 900, parts, notes, use + fus)
    if f is not None:
        nf, _ = fused([])          # 간호학과는 전 과목을 반영해 융합선택을 대신할 남은 과목이 없다
        cell = _cell(r["score"], 900) + (_also("간호", rnd(main(n_avg) + nf, 2), 900) if nf is not None else "<br><span class='na'>간호는 대학 탭</span>")
        r["cells"] = {"일반교과전형": cell, "지역교과전형": cell}
    return r


KS = {1: 100, 2: 96, 3: 92, 4: 88, 5: 84}


def kyungsung(R):
    """경성대: 일반계고교과는 교과별 3과목, 지역인재는 상위 10과목, 약학과는 전 과목(이수단위 가중). 100점."""
    xs, val = _g(R), lambda s: KS[s["grade"]]
    if not xs:
        return None
    a, miss = _each(xs, 3)
    b = _top(xs, 10)
    sa, sb = rnd(_mean(a, val), 2), rnd(_mean(b, val), 2)
    notes = ["전형 총점의 만점은 원문에 없어 등급별 반영점수(100~84점)의 평균으로 보입니다.",
             "이수단위를 곱하는 식은 약학과에만 있어, 다른 모집단위는 곱하지 않은 평균으로 계산했습니다.",
             "'사회 또는 과학 교과에서 3과목'은 두 교과를 합쳐 등급이 좋은 3과목으로 보았습니다.", HIST, NOROUND]
    if miss:
        notes.insert(0, f"아직 3과목이 안 되는 교과({', '.join(miss)})가 있어 지금 있는 과목으로만 평균을 냈습니다.")
    r = U._res("경성대", "일반계고교과(교과 100%)", "score", "경성대 2028 대학입학전형 시행계획 16쪽", sa, 100,
               [("일반계고교과(교과별 3과목)", f"{sa}/100 ({len(a)}과목)"), ("지역인재(상위 10과목)", f"{sb}/100 ({len(b)}과목)"),
                ("약학과(전 과목)", f"{rnd(wavg(xs, val), 2)}/100 ({len(xs)}과목 {sum(s['credits'] for s in xs)}학점)")], notes, a)
    ph = _also("약학", rnd(wavg(xs, val), 2), 100)
    r["cells"] = {"일반계고교과전형": _cell(sa, 100) + ph, "지역인재전형": _cell(sb, 100) + ph}
    return r


DE = {1: 60, 2: 45, 3: 30, 4: 15, 5: 0}


def dongeui(R):
    """동의대: 상위 15과목 등급점수의 합(900점). 한의예과는 한문까지 전 과목 평균 × 15."""
    val = lambda s: DE[s["grade"]]  # noqa: E731
    use = _top(_g(R), 15)
    if not use:
        return None
    han = _g(R) + [s for s in R if s["grade"] and not s["area"] and ("한문" in s["subject"] or "한자" in s["subject"])]
    s1, s2 = rnd(_mean(use, val) * 15, 2), rnd(_mean(han, val) * 15, 2)
    r = U._res("동의대", "일반고교과(교과 90% + 출결 10%)", "score", "동의대 2028 대학입학전형 시행계획 44~45쪽", s1, 900,
               [_cnt(use, 15), ("한의예과(한문 포함 전 과목)", f"{s2}/900 ({len(han)}과목)")],
               _less(15, use, False) + ["출결 100점은 빼고 900점 만점으로 보입니다.", "이수학점은 곱하지 않습니다(원문).", HIST], use)
    r["cells"] = {"일반고교과전형": _cell(s1, 900) + _also("한의예", s2, 900), "지역인재교과전형": _cell(s2, 900)}
    return r


KN = {1: 100, 2: 97, 3: 92, 4: 85, 5: 76}


def kyungnam(R):
    """경남대: 상위 15과목 반영점수의 합(1,500점). 융합선택은 2과목까지."""
    use = []
    for s in _top(_g(R), 99):
        if len(use) < 15 and not (s["kind"] == "융합" and sum(x["kind"] == "융합" for x in use) >= 2):
            use.append(s)
    if not use:
        return None
    sc = rnd(_mean(use, lambda s: KN[s["grade"]]) * 15, 2)
    r = U._res("경남대", "일반·지역인재(교과 100%)", "score", "경남대 2028 대학입학전형 시행계획 11~12쪽", sc, 1500, [_cnt(use, 15)],
               _less(15, use) + ["이수학점은 곱하지 않고, 융합선택은 2과목까지만 넣습니다(원문).", "모두 5등급이어도 1,140점이라 점수 차이가 작게 보입니다.",
                                 "일반면접전형은 이 점수로 1단계(4배수)를 뽑고, 체육교육과는 교과 900점으로 바꾸어 반영합니다.", HIST], use)
    r["cells"] = {"일반전형·지역인재전형": _cell(sc, 1500), "일반면접전형": _cell(sc, 1500) + "<br><span class='na'>1단계</span>"}
    return r


SL = {1: 100, 2: 97, 3: 92, 4: 85, 5: 76}


def silla(R):
    """신라대: 상위 14과목 환산점수 평균 × 10. 성취도·지역인재전형은 성취도 상위 14과목(800점)."""
    use = _top(_g(R), 14)
    if not use:
        return None
    sc = rnd(_mean(use, lambda s: SL[s["grade"]]) * 10, 2)
    a = _top([s for s in R if s["area"] and s["ach"] and not s["subject"].startswith("과학탐구실험")], 14, lambda s: G2A[s["ach"]])
    sa = rnd(_mean(a, lambda s: SL[G2A[s["ach"]]]) * 8, 2) if a else None
    r = U._res("신라대", "일반고교과(교과 100%)", "score", "신라대 2028 대학입학전형 시행계획 '학교생활기록부 반영방법'", sc, 1000,
               [_cnt(use, 14)] + ([("성취도·지역인재전형(성취도 상위 14과목)", f"{sa}/800 ({len(a)}과목)")] if a else []),
               _less(14, use) + ["이수학점은 곱하지 않습니다. 원문 예시 계산(918.57점)과 같은 방법입니다.",
                                 "성취도전형과 지역인재전형은 출결 200점을 뺀 800점 만점으로 보입니다. 성취도가 3단계인 과학탐구실험은 뺐습니다.", HIST], use)
    r["cells"] = {"일반고교과·지역인재전형": _cell(sc, 1000) + (f"<br><span class='na'>지역인재 {sa} / 800</span>" if a else "")}
    if a:
        r["cells"]["성취도전형"] = _cell(sa, 800)
    return r


DS = {1: 100, 2: 98, 3: 96, 4: 94, 5: 92}


def dongseo(R):
    """동서대: 일반계교과는 14과목, 고교생활우수자·학생부면접은 10과목의 환산점수를 만점에 맞춰 환산."""
    use, ten = _top(_g(R), 14), _top(_g(R), 10)
    if not use:
        return None
    m = _mean(ten, lambda s: DS[s["grade"]])
    # 80%·70% 표는 1등급이 80·70이고 등급마다 똑같이 2점씩 준다(원문 표)
    return U._res("동서대", "일반계교과(교과 100%)", "score", "동서대 2028 대학입학전형 시행계획 15쪽", rnd(_mean(use, lambda s: DS[s["grade"]]) * 10, 2), 1000,
                  [_cnt(use, 14), ("고교생활우수자(상위 10과목)", f"{rnd((m - 20) * 10, 2)}/800 (출결 200점 제외)"),
                   ("학생부면접(상위 10과목)", f"{rnd((m - 30) * 10, 2)}/700 (면접 300점 제외)")],
                  _less(14, use, False) + ["원문에는 '14과목'이라고만 있어 등급이 좋은 과목부터 골랐습니다.", "이수학점을 곱한다는 말이 없어 곱하지 않았습니다.",
                                          "모두 5등급이어도 920점이라 점수 차이가 작게 보입니다.", HIST, NOROUND], use)


BF = {1: 100, 2: 98, 3: 96, 4: 90, 5: 70}


def bufs(R):
    """부산외대: 국·수·영·사·과·제2외국어 상위 14과목 평균 × 9(900점), 정수로 반올림. 교과면접은 상위 10과목 × 6.3."""
    ok = [s for s in R if (s["area"] or (any(w in s["subject"] for w in U.LANG2) and "한문" not in s["subject"] and "한자" not in s["subject"])) and not _sf(s)]
    use, ten = _top([s for s in ok if s["grade"]], 14), _top([s for s in ok if s["grade"]], 10)
    if not use:
        return None
    a = _top([s for s in ok if s["ach"] and not s["subject"].startswith("과학탐구실험")], 14, lambda s: G2A[s["ach"]])
    v = lambda s: BF[s["grade"]]  # noqa: E731
    parts = [_cnt(use, 14)]
    if a:
        parts.append(("일반고교과(성취도) 상위 14과목", f"{rnd(_mean(a, lambda s: BF[G2A[s['ach']]]) * 9, 0)}/900 ({len(a)}과목)"))
    parts.append(("교과면접(석차등급 상위 10과목)", f"{rnd(_mean(ten, v) * Fraction(63, 10), 0)}/630 (면접 300점과 출결 70점 제외)"))
    return U._res("부산외국어대", "일반고교과(교과 90% + 출결 10%)", "score", "부산외국어대 2028 대학입학전형 시행계획 '반영교과 및 반영방법'",
                  rnd(_mean(use, v) * 9, 0), 900, parts,
                  _less(14, use) + ["출결 100점은 빼고 900점 만점으로 보입니다. 점수는 원문대로 정수로 반올림했습니다.",
                                    "제2외국어도 반영합니다. 사회·과학 융합선택은 반영하지 않습니다. 이수학점은 곱하지 않습니다.",
                                    "성취도전형에서도 사회·과학 융합선택을 뺐습니다(원문에 이 전형만 따로 적은 말이 없음).", HIST], use)


CS = {1: 90, 2: 88, 3: 85, 4: 81, 5: 76}


def changshin(R):
    """창신대: 상위 12과목 반영점수 평균 × 10(900점). CSU면접은 × 6."""
    use = _top(_g(R), 12)
    if not use:
        return None
    m = _mean(use, lambda s: CS[s["grade"]])
    return U._res("창신대", "일반교과·지역인재(교과 + 출결 100%)", "score", "창신대 2028 대학입학전형 시행계획 7·11쪽", rnd(m * 10, 2), 900,
                  [_cnt(use, 12), ("CSU면접전형", f"{rnd(m * 6, 2)}/540 (출결 60점과 면접 400점 제외)")],
                  _less(12, use, False) + ["출결 100점은 빼고 900점 만점으로 보입니다. 모두 5등급이어도 760점이라 점수 차이가 작게 보입니다.",
                                          "이수학점은 곱하지 않습니다(원문 산출식).", HIST, NOROUND], use)


# ---------- 평균 등급만 보이는 대학 ----------

WHY = "등급별 환산점수표가 시행계획에 없어(모집요강에서 확인) 아직 점수를 낼 수 없습니다. 반영 과목의 평균 등급만 보입니다."


def _grade(univ, name, src, lines, notes, why=WHY, label=None):
    """lines: [(이름, 과목들, 이수학점 가중 여부)]. 과목이 없는 줄은 뺀다."""
    lines = [x for x in lines if x[1]]
    if not lines:
        return None
    parts = [(n, f"{rnd(wavg(xs, lambda s: s['grade']) if w else _mean(xs, lambda s: s['grade']), 2)}등급 ({len(xs)}과목)") for n, xs, w in lines]
    r = U._res(univ, name, "avg", src, None, None, parts, [why, *notes], lines[0][1])
    r["label"] = label or "점수표 미공개"
    r["same"] = True           # 이 대학의 교과전형은 모두 같은 까닭으로 점수가 없다
    return r


def pukyong(R):
    g = [s for s in _g(R) if s["kind"] != "융합"]
    com, gen = [s for s in g if s["kind"] == "공통"], [s for s in g if s["kind"] == "일반"]
    line = lambda drop: com + [s for s in gen if s["area"] != drop]  # noqa: E731
    return _grade("국립부경대", "교과성적우수인재·지역혁신인재·백경인재(교과 90% + 출석 10%)", "국립부경대 2028 대학입학전형 시행계획 34~35쪽",
                  [("인문·사회계 공통·일반선택 평균", line("과학"), 1), ("자연계 공통·일반선택 평균", line("사회"), 1), ("공통계·예체능계 공통·일반선택 평균", line(None), 1)],
                  ["교과 점수는 1등급 900점, 2등급 880점, 3등급 850점, 4등급 820점, 5등급 790점입니다.",
                   "진로선택은 성취도로 점수를 더하는데 더하는 점수가 원문에 없습니다. 융합선택은 반영하지 않습니다.",
                   "반영 과목의 이수학점 합이 60학점보다 적으면 5점을 깎습니다(진로·융합선택은 세지 않음).",
                   "일어일문·국제지역·중국학과는 제2외국어도 반영합니다. " + HIST],
                  "등급별 점수표는 있지만, 석차등급에 성취도 분포를 더해 '상세석차등급'을 만드는 식이 시행계획에 없어 점수를 낼 수 없습니다. 석차등급 평균만 보입니다.", "산출식 미공개")


def kmou(R):
    def line(drop):
        xs = [s for s in R if s["area"] and s["area"] != drop]
        fus = _top([s for s in xs if _sf(s) and s["ach"]], 3, lambda s: G2A[s["ach"]])
        return [s for s in xs if s["grade"] and not _sf(s)] + [dict(s, grade=G2A[s["ach"]]) for s in fus]
    if not _g(R):
        return None
    return _grade("국립한국해양대", "교과성적우수자·지역인재(교과 100%)", "국립한국해양대 2028 대학입학전형 시행계획 8쪽",
                  [("자연계(국·영·수·과) 평균", line("사회"), 1), ("인문·사회계(국·영·수·사) 평균", line("과학"), 1)],
                  ["사회·과학 융합선택은 성취도(A 1등급~E 5등급)가 좋은 3과목만 넣었습니다.",
                   "이수학점을 곱하는지 원문에 없어, 곱한 평균으로 보였습니다.",
                   "반영 과목의 이수학점 합이 40학점보다 적으면 만점의 1.5%, 60학점보다 적으면 1%를 깎습니다. " + HIST],
                  "평균 등급을 점수(기본 800점 + 200점)로 바꾸는 식이 시행계획에 없어 점수를 낼 수 없습니다. 반영 과목의 평균 등급만 보입니다.", "산출식 미공개")


def inje(R):
    g, top = _g(R), _top(_g(R), 14)
    return _grade("인제대", "학생부교과·지역인재·면접·의예·약학", "인제대 2028 대학입학전형 시행계획 20쪽",
                  [("상위 14과목 평균", top, 0), ("의예·약학과(국·수·영·과 전 과목) 평균", [s for s in g if s["area"] != "사회"], 1)],
                  _less(14, top) + ["의예과와 약학과만 이수학점을 곱합니다. " + HIST])


def kosin(R):
    g = _g(R)
    cr = {a: sum(s["credits"] for s in g if s["area"] == a) for a in ("사회", "과학")}
    drop = "과학" if cr["사회"] > cr["과학"] else "사회"
    ten, fif = _top(g, 10), _top(g, 15)
    return _grade("고신대", "일반고교과·지역인재교과·서류면접", "고신대 2028 대학입학전형 시행계획 11쪽",
                  [("10과목 평균", ten, 1), ("간호학과 15과목 평균", fif, 1), (f"의예과(국·수·영·{'사회' if drop == '과학' else '과학'} 전 과목) 평균", [s for s in g if s["area"] != drop], 1)],
                  _less(10, ten, False) + (_less(15, fif, False) if len(ten) >= 10 and len(fif) < 15 else [])
                  + ["원점수·과목평균·성취도 비율도 함께 반영하는데 산출식이 원문에 없습니다.",
                     "과목은 등급이 좋은 순으로, 같으면 이수학점이 많은 순으로 골랐습니다. 의예과는 사회와 과학 가운데 이수학점 합이 많은 교과만 반영합니다."],
                  label="산출식 미공개")


def tu(R):
    use = _top(_g(R), 14)
    return _grade("동명대", "일반고교과·일반고면접·지역인재", "동명대 2028 대학입학전형 시행계획 5쪽", [("상위 14과목 평균", use, 0)],
                  _less(14, use, False) + ["이수학점은 곱하지 않습니다(원문). " + HIST])


def kaya(R):
    use = _top(_g(R), 12)
    return _grade("가야대", "일반·가야인재·지역인재(교과 100%)", "가야대 2028 대학입학전형 시행계획 '학교생활기록부 반영방법'", [("상위 12과목 평균", use, 0)],
                  _less(12, use) + ["이수학점을 곱한다는 말이 원문에 없어 곱하지 않았습니다. 스포츠재활복지학과는 체육도 1과목까지 넣습니다. " + HIST])


def cup(R):
    g = [s for s in R if s["grade"]]
    must, _ = _each(_g(R), 2)
    use = must + _top([s for s in g if s not in must], 6)
    return _grade("부산가톨릭대", "교과일반·교과공동체·교과진로", "부산가톨릭대 2028 대학입학전형 시행계획 6쪽", [("14과목 평균", use, 0)],
                  _less(14, use, False) + ["국어·영어·수학·탐구(사회와 과학)에서 2과목씩, 나머지 6과목은 전체 과목에서 등급이 좋은 순으로 골랐습니다.",
                                          "이수학점을 곱한다는 말이 원문에 없어 곱하지 않았습니다."])


def bpu(R):
    return _grade("부산장신대", "일반(특수교육과)·추천제(신학과)", "부산장신대 2028 대학입학전형 시행계획 '학교생활기록부 교과성적 반영 방법'",
                  [("석차등급이 있는 전 과목 평균", [s for s in R if s["grade"]], 1)],
                  ["이수학점을 곱하는지 원문에 없어, 곱한 평균으로 보였습니다.", "학생부 550점에 면접 450점을 더해 뽑습니다. 점수표에서 5등급은 350점입니다."],
                  "점수표에 5등급제 1등급이 550점과 525점 두 칸에 걸쳐 적혀 있어 점수를 하나로 정할 수 없습니다. 석차등급 평균만 보입니다.", "점수표 확인 필요")


def ysu(R):
    g = _g(R)
    use = _top(g, 12)
    first = [x for a in ("국어", "영어", "수학") for x in _top([s for s in g if s["area"] == a], 1)]
    nurse = first + _top([s for s in g if s not in first], 12 - len(first))
    return _grade("영산대", "일반계고·면접·교과", "영산대 2028 대학입학전형 시행계획 7쪽",
                  [("상위 12과목 평균", use, 0), ("간호학과(국·영·수 1과목씩 포함) 평균", nurse, 0)],
                  _less(12, use) + ["이수학점을 곱한다는 말이 원문에 없어 곱하지 않았습니다. 예능·체능 계열은 미술·체육도 넣습니다. " + HIST])


CALCS = {"국립부경대": pukyong, "국립창원대": changwon, "국립한국해양대": kmou, "동아대": donga, "울산대": ulsan, "인제대": inje, "고신대": kosin,
         "경성대": kyungsung, "동의대": dongeui, "경남대": kyungnam, "동명대": tu, "신라대": silla, "가야대": kaya, "동서대": dongseo,
         "부산가톨릭대": cup, "부산외국어대": bufs, "부산장신대": bpu, "영산대": ysu, "창신대": changshin}
