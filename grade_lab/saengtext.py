"""학생부 글(세특·자율·동아리·진로·행특)에서 상담에 쓸 거리를 찾는다. AI는 쓰지 않고 정한 낱말과 규칙으로만 찾는다.

점수나 등급을 매기지 않는다. 낱말이 몇 번 나왔는지로는 학생을 견줄 수 없으므로, 개수 대신 원래 문장을 보여 준다.
  1) 무엇이 적혀 있나   학년·영역마다 글자 수, 들은 과목 가운데 세특이 없는 과목
  2) 이어지는 주제      서로 다른 학년의 기록에 함께 나온 낱말(많은 학생에게 나오는 흔한 말은 뺀다)
  3) 결과가 없는 계획   '~하기로 함'처럼 계획으로 끝나고 그 뒤에 결과가 적히지 않은 문장
  4) 평가요소별 문장    대학이 함께 쓰는 서류 평가요소(학업·진로·공동체역량)에 가까운 문장
  5) 물어볼 것          위에서 찾은 문장으로 만든 질문. 질문마다 근거 문장을 함께 보인다
"""
from __future__ import annotations

import html
import re
from collections import Counter

E = lambda s: html.escape(str(s if s is not None else ""), quote=True)  # noqa: E731
AREAS = ("자율", "동아리", "진로", "세특", "행특")
AREA_NAME = {"자율": "자율·자치활동", "동아리": "동아리활동", "진로": "진로활동", "봉사": "봉사활동", "세특": "세특", "행특": "행동특성 및 종합의견"}

# (역량, 항목, 낱말, 한 문장에 있어야 하는 낱말 수)
ITEMS = (
    ("학업역량", "학업 태도", "스스로 자발적 주도적으로 꾸준히 예습 복습 보충 더알아보 찾아읽 추가로학습 의문을가지 끈기 질문하", 1),
    ("학업역량", "탐구력", "탐구 실험 보고서 조사 분석 가설 검증 연구 자료를수집 논문 호기심 의문 원리 고찰 설계 비교", 3),
    ("진로역량", "진로 탐색 활동과 경험", "진로 희망 전공 직업 멘토 탐방 특강 진학 장래 학과", 2),
    ("공동체역량", "협업과 소통", "협력 협업 모둠 조원 부원 토론 의견을조율 의견을나누 소통 역할을나누 경청 함께", 2),
    ("공동체역량", "나눔과 배려", "배려 도움을주 도와주 봉사 나눔 멘토링 가르쳐 가르치 어려움을겪는 먼저다가 도우미 설명해주", 1),
    ("공동체역량", "성실성과 규칙 준수", "성실 책임감 맡은바 규칙 약속 빠짐없이 끝까지 묵묵히 개근", 1),
    ("공동체역량", "리더십", "회장 반장 실장 부장으로 팀장 조장 이끌 주도하여 기획하 동아리장 학생회 앞장", 1),
    ("스스로 이어 간 모습", "문제 해결", "문제를발견 한계를느끼 시행착오 실패 해결하기위해 보완 대안 다시시도 원인을찾 수정하여 개선", 1),
    ("스스로 이어 간 모습", "이어 간 탐구", "연계하여 확장하여 심화하여 후속 다음단계 발전시켜 이를계기로 더나아가 이어서 앞선", 1),
)
METHODS = (("실험", "실험 측정 관찰 검출"), ("조사", "조사 자료를수집 설문 인터뷰 문헌"), ("분석", "분석 해석 비교 분류"), ("증명", "증명 유도 추론 논증"),
           ("제작", "제작 구현 개발 모형 시제품 코딩 프로그래밍"), ("글쓰기", "보고서 에세이 논술 칼럼 서평 감상문 소감문"), ("발표", "발표 프레젠테이션 시연"),
           ("토론", "토론 토의 찬반"), ("그림·그래프", "그래프 시각화 인포그래픽 도식"))
NOT = ("대표적", "부장님", "실패하지")

PLAN = re.compile(r"(계획함|계획을세움|계획하였음|하기로함|하기로하였음|보기로함|보기로하였음|해보고자함|해보고자하였음|탐구하고자함|탐구하고자하였음|알아보기로함|알아보기로하였음|"
                  r"알아보고자함|알아보고싶다고함|탐구하고싶다고함|탐구할것을다짐함|후속탐구로남김)[.。]?$")
RESULT = re.compile(r"결과|결론|확인함|확인하였|검증|도출|완성|산출|밝혀|밝힘|나타남|입증|성공|측정|얻었|알게됨|알아냄|정리함|정리하여|증명|분석함|분석하여|고안|제작|구현|규명|해결|"
                    r"비교함|비교하여|적용함|적용하여|발표함|깨달|찾아냄|이끌어냄|만들어냄")

# 이어지는 주제로 삼지 않는 말
STOP = set("""활동 자치활동 자율활동 동아리활동 진로활동 봉사활동 특기사항 세부능력 학교 학급 학생 학년 학기 교사 선생님 친구 친구들 급우 급우들 부원 부원들 조원 모둠 모둠원 동급생 선배 후배 구성원
수업 시간 과목 교과 단원 과제 활동지 수행평가 보고서 발표 토론 탐구 실험 조사 분석 프로젝트 논문 자료 독서 도서 영상 포스터 작품 글 축제 예술제 체육대회 캠프 특강 멘토링 캠페인 대회 행사 경기 종목
자신 스스로 직접 함께 서로 먼저 계속 다시 매우 가장 특히 또한 다양 다양한 여러 이후 이때 이를 이러한 그러한 이를통해 통해 대해 위해 관련 통한 대한 위한 따른 관한 바탕 기반 중심 전체 부분 이상 이하 정도 수준 경우 때문
이해 생각 의견 질문 문제 방법 사용 필요 중요 학습 설명 실제 관심 개념 내용 주제 과정 결과 모습 진행 수립 참여 확인 제시 제안 계획 역할 능력 태도 자세 경험 사례 상황 방향 목표 정보 지식 분야 분위기 기준 요소 조건 측면 관점 해석 인식 판단 관리 기능 구성 구조 연결 방식 전달 유지 조정 완성 기존 주변 현대 모든 어려움 변화
성취 평가 기록 역량 학업 우수 탁월 뛰어남 성실 책임 책임감 배려 소통 협력 협업 나눔 리더십 규칙 준수 공감 열정 의지 흥미 호기심 끈기 노력 향상 성장 발전 기여 도움 정리 작성 제출 준비 연습 반복 표현 발휘 관찰 활용 적용 응용 비교 고찰 도출 계산 사고 연구 심화 확장 연계 탐색 해결 강화 제작 설계 구현 선택 강조 실천 소개 파악 특징 이유 발생 의미 방안 원리 원인 근거 대상 종류 차이 공식 한계 의문 궁금증 핵심 효과 효과적 적극 적극적 긍정적 구체적 논리적 체계적 비판적 창의적 주도적 객관적 과학적 수학적 전반 기타 일상 생활 사회 문화 세계 인간 개인 사람 우리 현재 과거 미래 오늘
돋보임 보임 보여줌 드러냄 드러남 나타냄 인상적 기울임 진로 희망 전공 직업 장래 꿈 학과 진학 자율 동아리 봉사 회장 부장 반장 실장 팀장 조장 팀 학교생활 가능성 중요성 필요성 문제점 영향 증가 감소 최대 최소 최적 사이 다음 이전 처음 마지막 하나 가지 다른 어떤 새로운 어떻게 무엇 있음 없음 이야기 아이디어 주장 배경 기회 고려 시도 이용 설정 관계 기본 심층 깊이 폭 속 점 값 것 수 등
속에서 깊은 학생임 공을 검증 성능 예측 피드백 프로그램 시스템 보호 성찰 조별 조화 법칙 헌신 존중 갈등 연주 재질 간의 간에 상호 상호작용 긍정 부정 효율 효율적 다각도 다각적 시각 정신 덕분 능동적 자발적 체력 동작 자기주도적 주도 수행평 이론 단순 풀이 문항 문장 단어 어휘 지문 작용 기반으 실제로 스스 모델 그래프 측정 모형 일반 공통 매체 개선 보완 조절 조율 완성도 집중 집중력 자신감 이끌어 마음 느낌 소감 감상 수행 실시 운영 담당 맡아 맡은 주어진 갖고 가지고 정확 정확성 정확히 꼼꼼 안정적 지속적 지속 적절 적합 명확 상세 전문성 전문적 전문가 신뢰 신뢰성 안전 환경 기술""".split())
SUFFIX = re.compile(r"(적인|적으로|하는지|되는지|하면서|하였음|하기로|이라고|으로써|로부터|에게서|에서의|이라는|이라|라는|에서도|에서는|에서|에게|하는|되는|하며|하고|하여|해서|하기|하지|되어|된|될|라고|으로|부터|까지|처럼|보다|만큼|으로서|로서|이며|이나|이고|들|을|를|이|가|은|는|의|에|와|과|로|도|만|한|할|함|했|해|됨|하|되)$")

_flat = lambda s: re.sub(r"\s+", "", s)  # noqa: E731


def sentences(body: str) -> list[str]:
    """'~함. ' 처럼 한글이나 따옴표·괄호 뒤의 마침표에서만 끊는다(날짜와 소수점에서는 끊지 않는다)."""
    return [s.strip() for s in re.split(r"(?<=[가-힣\)'’\"”]\.)\s*(?=\S)", body or "") if len(_flat(s)) >= 6]


def topic_words(text: str) -> Counter:
    out = Counter()
    for w in re.findall(r"[가-힣A-Za-z][가-힣A-Za-z0-9]*", text):
        raw = w
        if SUFFIX.fullmatch(w):
            continue
        for _ in range(3):
            short = SUFFIX.sub("", w)
            if len(short) < 2 or w in STOP:
                break
            w = short
        if not 2 <= len(w) <= 10 or w in STOP or raw in STOP or re.search(r"(있|없|같|많|적|높|낮|스럽|스러운|였|었|려|며|고|게|지|어|여|던|않|내|아|짐|임)$", w):
            continue
        if re.fullmatch(r"[A-Za-z]", w):
            continue
        out[w] += 1
    return out


_common = {"key": None, "words": set()}


def common_words(con) -> set:
    """저장된 학생 가운데 다섯에 하나 넘게 나오는 말(학교 행사 이름, 과목에서 늘 배우는 말). 여덟 명은 있어야 가른다."""
    key = con.execute("SELECT COUNT(*), MAX(import_id), TOTAL(LENGTH(body)) FROM saenggibu_text").fetchone()
    key = (con.execute("PRAGMA database_list").fetchone()[2],) + tuple(key)
    if _common["key"] != key:
        per = {}
        for uid, body in con.execute("SELECT uid, body FROM saenggibu_text WHERE area<>'희망분야'"):
            per.setdefault(uid, set()).update(topic_words(body))
        df = Counter(w for s in per.values() for w in s)
        n = len(per)
        _common.update(key=key, words={w for w, k in df.items() if n >= 8 and k > max(2, n * 0.2)})
    return _common["words"]


def load(con, uid) -> list[dict]:
    rows = con.execute("SELECT grade, area, subject, body, printed FROM saenggibu_text WHERE uid=? ORDER BY grade, rowid", (uid,)).fetchall()
    return [dict(zip(("grade", "area", "subject", "body", "printed"), r)) for r in rows]


def where(r) -> str:
    return f"{r['grade']}학년 " + (r["subject"] or "세특(과목 확인 안 됨)" if r["area"] == "세특" else AREA_NAME.get(r["area"], r["area"]))


def josa(word, pair) -> str:
    """'을를', '이가', '과와' 가운데 앞말의 받침에 맞는 것."""
    w = re.sub(r"[^가-힣A-Za-z0-9ⅠⅡ]+$", "", word or "")
    c = w[-1:] or "가"
    if "가" <= c <= "힣":
        return pair[0] if (ord(c) - 0xAC00) % 28 else pair[1]
    return pair[0] if c in "013678LMNRlmnrⅠ" else pair[1]


def _subject_key(s):
    return re.sub(r"\s*\([12]학기\)$", "", s).replace(" ", "")


def find_items(recs) -> list[dict]:
    out = []
    pool = [(r, s, _flat(s)) for r in recs for s in sentences(r["body"])]
    for group, name, words, need in ITEMS:
        ws, hits = words.split(), []
        for r, s, f in pool:
            for x in NOT:
                f = f.replace(x, "")
            got = [w for w in ws if w in f]
            if len(got) >= need:
                hits.append((len(got), 0 if 30 <= len(f) <= 130 else -1, r, s))
        hits.sort(key=lambda h: (-h[0], -h[1], -h[2]["grade"]))
        # 앞의 세 문장은 서로 다른 기록에서 고른다
        first, rest, seen = [], [], set()
        for _, _, r, s in hits:
            k = (r["grade"], r["area"], r["subject"])
            (first if len(first) < 3 and k not in seen else rest).append({"where": where(r), "text": s})
            seen.add(k)
        out.append({"group": group, "name": name, "first": first, "rest": rest[:12]})
    return out


def find_plans(recs) -> list[dict]:
    out = []
    for r in recs:
        ss = sentences(r["body"])
        for i, s in enumerate(ss):
            if PLAN.search(_flat(s)) and not RESULT.search(_flat(" ".join(ss[i + 1:]))):
                out.append({"where": where(r), "rec": r, "text": s})
                break
    return out


def find_chain(recs, common=frozenset(), subjects=()) -> list[dict]:
    """서로 다른 학년의 기록에 함께 나온 낱말. [{word, places:[{where, text}], grades}]"""
    skip = {re.sub(r"[0-9ⅠⅡ]+$", "", _flat(s)) for s in subjects}
    at = {}
    for i, r in enumerate(recs):
        for w, n in topic_words(r["body"]).items():
            at.setdefault(w, []).append((i, n))
    out = []
    for w, xs in at.items():
        gs = {recs[i]["grade"] for i, _ in xs}
        if len(gs) < 2 or w in common or any(s.startswith(w) for s in skip) or len(xs) > 5:
            continue
        deep = sum(1 for _, n in xs if n > 1)                          # 한 기록 안에서 거듭 나온 말일수록 그 활동의 주제에 가깝다
        if not deep and len(w) < (3 if common else 4):
            continue
        out.append((len(gs), deep * 2 + min(len(w), 6) * 1.2 - len(xs) * 0.4, w, [i for i, _ in xs]))
    out.sort(key=lambda x: (-x[0], -x[1], x[2]))
    res, used = [], Counter()
    for _, _, w, idx in out:
        if any(w in r["word"] or r["word"] in w for r in res):          # '열섬'과 '열섬현상'은 하나로
            continue
        key = tuple(idx)
        if used[key] >= 1:                                             # 같은 두 기록에서 나온 말은 하나만
            continue
        used[key] += 1
        places, seen = [], set()
        for i in idx:
            r = recs[i]
            s = next((s for s in sentences(r["body"]) if w in s), None)
            if s and (r["grade"], where(r)) not in seen:
                seen.add((r["grade"], where(r)))
                places.append({"where": where(r), "grade": r["grade"], "text": s})
        if len({p["grade"] for p in places}) > 1:
            res.append({"word": w, "places": places})
        if len(res) >= 6:
            break
    return res


def methods(body) -> list[str]:
    f = _flat(body)
    return [n for n, ws in METHODS if any(w in f for w in ws.split())]


def cut(s, n=70):
    s = s.strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + " …"


def questions(recs, plans, chain) -> list[dict]:
    """[{q, why, where, text}] 모두 8개까지."""
    out = []
    for p in plans[:2]:
        out.append({"q": f"{p['where']} 기록이 계획으로 끝납니다. 그 뒤에 실제로 해 보았나요? 해 보았다면 무엇을 알게 되었고, 못 했다면 무엇이 막았나요?",
                    "why": "계획과 실제로 한 일 나누기", "where": p["where"], "text": p["text"]})
    for c in chain[:2]:
        a, b = c["places"][0], next(x for x in reversed(c["places"]) if x["grade"] != c["places"][0]["grade"])
        out.append({"q": f"{a['where']}에서도, {b['where']}에서도 '{c['word']}'{josa(c['word'], '을를')} 다루었습니다. 두 활동은 어떻게 이어지나요? 두 번째에 더 알게 된 것은 무엇인가요?",
                    "why": "이어지는 관심 확인", "where": f"{a['where']} · {b['where']}", "text": f"{cut(a['text'], 90)} / {cut(b['text'], 90)}"})
    used = {q["where"] for q in out}
    ask = {"세특": "이 활동에서 스스로 한 일은 무엇이고, 가장 막혔던 곳은 어디였나요?", "동아리": "함께한 일 가운데 직접 맡은 부분은 무엇이었나요? 예상과 달랐던 점도 이야기해 주세요.",
           "진로": "이 경험이 진로를 정하는 데 어떤 영향을 주었나요?", "자율": "이 활동에서 맡은 역할은 무엇이었나요? 의견이 갈렸을 때는 어떻게 했나요?",
           "행특": "이렇게 적힌 까닭이 될 만한 일을 하나 떠올려 이야기해 줄 수 있나요?"}
    for area, room in (("세특", 2), ("동아리", 1), ("진로", 1), ("행특", 1), ("자율", 1)):
        xs = []
        for r in recs:
            if r["area"] != area or where(r) in used:
                continue
            best = max(sentences(r["body"]), key=lambda s: (len(methods(s)), 30 <= len(s) <= 120, len(s)), default=None)
            if best:
                xs.append((r["grade"], len(methods(best)), r, best))
        for _, _, r, s in sorted(xs, key=lambda x: (-x[0], -x[1]))[:room]:
            if len(out) < 8:
                out.append({"q": f"{where(r)}에 적힌 {'내용' if area == '행특' else '활동'}입니다. {ask[area]}", "why": "한 일과 까닭 확인", "where": where(r), "text": s})
    return out


def build(con, uid) -> dict | None:
    rows = load(con, uid)
    if not rows:
        return None
    recs = [r for r in rows if r["area"] != "희망분야"]
    taken = {}
    got_g = {g for g, in con.execute("SELECT DISTINCT grade FROM naesin_official WHERE uid=?", (uid,))}
    for g, s in con.execute("SELECT grade, subject FROM naesin_official WHERE uid=?", (uid,)):
        taken.setdefault(g, set()).add(s)
    for g, s in con.execute("SELECT DISTINCT e.grade, s.subject FROM naesin_scores s JOIN naesin_exams e USING(nexam_id) WHERE s.uid=?", (uid,)):
        if g not in got_g:                     # 학생부 성적이 없는 학년은 일람표에 있는 과목으로 본다
            taken.setdefault(g, set()).add(s)
    cover, missing = {}, []
    for g in sorted({r["grade"] for r in rows} | set(taken)):
        cover[g] = {a: sum(len(_flat(r["body"])) for r in recs if r["grade"] == g and r["area"] == a) for a in AREAS}
        have = {p for r in recs if r["grade"] == g and r["area"] == "세특" for p in _subject_key(r["subject"]).split("·") + [_subject_key(r["subject"])]}
        cover[g]["n"] = sum(1 for r in recs if r["grade"] == g and r["area"] == "세특")
        missing += [(g, s) for s in sorted(taken.get(g, ())) if s.replace(" ", "") not in have]
    plans = find_plans(recs)
    chain = find_chain(recs, common_words(con), {s for v in taken.values() for s in v})
    return {"printed": rows[0]["printed"], "recs": recs, "wish": [(r["grade"], r["body"]) for r in rows if r["area"] == "희망분야"], "cover": cover, "missing": missing,
            "plans": plans, "chain": chain, "items": find_items(recs), "questions": questions(recs, plans, chain)}


# ---------- 화면 ----------

def _quote(x):
    return f"<p class='sgq'><span class='tag'>{E(x['where'])}</span> {E(x['text'])}</p>"


def day(p) -> str:
    y, m = p.split("-")
    return f"{y}년 {int(m)}월 출력본"


def tab_html(d, uid, csrf=None) -> str:
    if not d:
        return ("<h3>학생부 분석</h3><div class='card'><p style='margin:0'>아직 학생부 글이 없습니다. 나이스에서 <b>학교생활기록부를 반 전체로 한 파일(PDF)</b>로 받아 "
                "<a href='/upload'>자료 올리기</a>에 넣으면 학생마다 저절로 나뉘어 들어옵니다.</p></div>")
    head = "".join(f"<th>{AREA_NAME[a] if a != '행특' else '행동특성'}</th>" for a in AREAS)
    trs = "".join(f"<tr><td class='l'><b>{g}학년</b></td>" + "".join(
        f"<td>{(str(c['n']) + '과목 · ' if a == '세특' else '') + format(c[a], ',') + '자' if c[a] else '<span class=na>—</span>'}</td>" for a in AREAS) + "</tr>" for g, c in d["cover"].items())
    wish = " → ".join(f"{g}학년 {E(w)}" for g, w in d["wish"])
    miss = {}
    for g, s in d["missing"]:
        miss.setdefault(g, []).append(s)
    miss_t = "".join(f"<p style='margin:8px 0 0'><span class='tag todo'>세특 없음</span> <b>{g}학년</b> {E(', '.join(ss))}</p>" for g, ss in miss.items())
    out = (f"<h3>학생부 분석</h3><p class='sub'>{day(d['printed'])}에서 정한 낱말과 규칙으로 찾은 문장입니다. 점수를 매기거나 합격을 짐작하지 않습니다. 이번 학년 글은 아직 적는 중일 수 있습니다.</p>"
           f"<div class='card'><b>적혀 있는 것</b>{f' <span class=sub>· 희망분야 {wish}</span>' if wish else ''}"
           f"<div class='tablewrap' style='margin-top:8px'><table class='stick'><tr><th class='l'>학년</th>{head}</tr>{trs}</table></div>{miss_t}</div>")
    ch = "".join(f"<details class='sgd'><summary><b>{E(c['word'])}</b> <span class='sub'>{E(' → '.join(dict.fromkeys(p['where'] for p in c['places'])))}</span></summary>{''.join(_quote(p) for p in c['places'])}</details>"
                 for c in d["chain"]) or "<p class='sub' style='margin:8px 0 0'>두 학년에 걸쳐 나온 낱말을 찾지 못했습니다. 한 학년 글만 있거나, 같은 관심을 다른 말로 적었을 수 있습니다.</p>"
    pl = "".join(_quote(p) for p in d["plans"]) or "<p class='sub' style='margin:8px 0 0'>계획으로만 끝난 문장을 찾지 못했습니다.</p>"
    out += ("<div class='two' style='margin-top:12px'><div class='card'><b>학년을 넘어 이어지는 주제</b><p class='sub' style='margin:2px 0 0'>누르면 근거 문장이 나옵니다. 낱말이 같을 뿐 다른 뜻일 수 있으니 문장을 보고 판단하세요.</p>" + ch
            + "</div><div class='card'><b>계획으로 끝난 문장</b><p class='sub' style='margin:2px 0 0'>그 뒤에 무엇을 했는지 적혀 있지 않습니다. 실제로 했는지 물어보고, 했다면 이어서 적을 거리가 됩니다.</p>" + pl + "</div></div>")
    qs = "".join(f"<li><b>{E(q['q'])}</b><p class='sgq'>{E(q['text'])}</p></li>" for q in d["questions"])
    out += (f"<h3 style='margin-top:20px'>상담·면접 연습 때 물어볼 것</h3><div class='card'><ol class='sgo'>{qs}</ol></div>" if qs else "")
    groups = {}
    for x in d["items"]:
        groups.setdefault(x["group"], []).append(x)
    notes = {"진로역량": "들은 과목과 성취도는 '교과 이수' 탭에서 봅니다.", "스스로 이어 간 모습": "대학 공통 평가요소에는 없는 묶음입니다. 전공을 정하지 않고 뽑는 모집을 준비할 때 함께 보도록 앱이 따로 모았습니다.",
             "학업역량": "성적은 '성적 한눈에'와 '내신 상세'에서 봅니다."}
    cards = ""
    for g, xs in groups.items():
        cards += f"<div class='card'><b class='sgk'>{g}</b>" + (f"<p class='sub' style='margin:8px 0 0'>{notes[g]}</p>" if g in notes else "")
        for x in xs:
            cards += (f"<h4 class='sgh'><span>{x['name']}</span></h4>" + ("".join(_quote(q) for q in x["first"]) or "<p class='sub' style='margin:4px 0 0'>정한 낱말로는 찾지 못했습니다. 다른 말로 적혀 있을 수 있습니다.</p>")
                      + (f"<details class='sgd'><summary class='sub'>문장 {len(x['rest'])}개 더 보기</summary>{''.join(_quote(q) for q in x['rest'])}</details>" if x["rest"] else ""))
        cards += "</div>"
    out += f"<h3 style='margin-top:20px'>평가요소별로 모은 문장</h3><p class='sub'>대학이 함께 쓰는 서류 평가요소에 가까운 문장입니다. 문장 수가 많다고 더 좋은 것은 아닙니다.</p><div class='sgc'>{cards}</div>"
    full = ""
    for g in d["cover"]:
        rs = [r for r in d["recs"] if r["grade"] == g]
        full += "".join(f"<details class='sgd sgr'><summary><b>{E(where(r))}</b> " + "".join(f"<span class='tag'>{m}</span> " for m in methods(r["body"])) + f"</summary><p class='sgt'>{E(r['body'])}</p></details>" for r in rs)
    out += ("<h3 style='margin-top:20px'>원문에서 찾기</h3><div class='card' id='sgf'><input type='search' placeholder='찾을 낱말 (예: 통계)' aria-label='학생부 글에서 찾을 낱말' style='max-width:320px'> <span class='sub' role='status'></span>"
            f"{full}</div>{SCRIPT}")
    out += "<p class='sub' style='margin-top:12px'>상담 기록과 같이 지금 담임·학년부장·관리자만 봅니다. 칸 끝에서 잘린 줄을 이으면서 띄어쓰기가 원문과 조금 다를 수 있습니다.</p>"
    if csrf:
        out += (f"<form method='post' action='/saeng/delete' class='confirm' data-msg='이 학생의 학생부 글을 지울까요? 성적은 그대로 두며, 학생부를 다시 올리면 다시 들어옵니다.'><input type='hidden' name='token' value='{E(csrf)}'>"
                f"<input type='hidden' name='uid' value='{E(uid)}'><button class='btn danger' type='submit'>이 학생의 학생부 글 지우기</button></form>")
    return out


SCRIPT = """<script>(function(){const b=document.getElementById('sgf');if(!b)return;const i=b.querySelector('input'),n=b.querySelector('[role=status]');
b.querySelectorAll('.sgt').forEach(p=>p.dataset.t=p.textContent);
i.addEventListener('input',()=>{const q=i.value.trim();let k=0;b.querySelectorAll('.sgr').forEach(d=>{const p=d.querySelector('.sgt'),t=p.dataset.t,hit=q&&t.includes(q);
d.hidden=!!q&&!hit;d.open=!!hit;if(hit)k++;p.textContent='';if(!hit){p.textContent=t;return;}t.split(q).forEach((x,j)=>{if(j){const m=document.createElement('mark');m.textContent=q;p.append(m);}p.append(x);});});
n.textContent=q?(k?k+'개 기록에 있습니다':'찾지 못했습니다'):'';});})();</script>"""


def class_rows(con, members) -> list[dict]:
    return [{"m": m, "d": build(con, m["uid"])} for m in members]


def class_html(rows, y, g, c, can_upload=False) -> str:
    have = [r for r in rows if r["d"]]
    no = [r["m"] for r in rows if not r["d"]]
    up = " <a href='/upload'>자료 올리기</a>에 나이스 학교생활기록부를 <b>반 전체 한 파일(PDF)</b>로 넣으면 학생마다 저절로 나뉩니다." if can_upload else ""
    h = f"<h1>{g}학년 {c}반 학생부</h1><p class='sub'>학생부 글이 있는 학생 {len(have)}명 / {len(rows)}명.{up} 학생끼리 견주는 표가 아니라, 상담 전에 챙길 것을 찾는 표입니다.</p>"
    if not have:
        return h
    trs = ""
    for r in have:
        d, m = r["d"], r["m"]
        ms = [f"{s}({a})" for a, s in d["missing"]]
        miss = f"<span class='tag todo'>{len(ms)}과목</span> <span class='sub'>{E(', '.join(ms[:4]))}{' …' if len(ms) > 4 else ''}</span>" if ms else "<span class='na'>—</span>"
        none = "<span class='na'>—</span>"
        chips = " ".join(f"<span class='tag'>{E(x['word'])}</span>" for x in d["chain"][:4]) or none
        trs += (f"<tr><td class='l'><a href='/student?uid={E(m['uid'])}#saeng'>{m['number']}. {E(m['name'])}</a></td><td class='l'>{E(d['wish'][-1][1]) if d['wish'] else none}</td>"
                f"<td class='l'>{chips}</td>"
                f"<td>{len(d['plans']) or none}</td><td class='l'>{miss}</td><td>{day(d['printed']).replace(' 출력본', '')}</td></tr>")
    h += ("<div class='card'><div class='tablewrap'><table class='stick'><tr><th class='l'>학생</th><th class='l'>희망분야</th><th class='l'>학년을 넘어 이어지는 주제</th><th>계획으로 끝난 문장</th><th class='l'>세특이 없는 과목(학년)</th><th>출력</th></tr>"
          + trs + "</table></div></div>")
    if no:
        h += f"<p class='sub' style='margin-top:10px'>아직 학생부 글이 없는 학생: {E(', '.join(str(m['number']) + '번 ' + m['name'] for m in no))}</p>"
    return h


def delete(con, uid):
    con.execute("DELETE FROM saenggibu_text WHERE uid=?", (uid,))
    con.commit()


CSS = """
.sgq{margin:8px 0 0;padding:8px 12px;border-left:3px solid var(--line);font-size:14px;line-height:1.7;color:var(--ink-2)}
.sgd{margin-top:8px;border-top:1px solid var(--line);padding-top:8px}.sgd summary{cursor:pointer;line-height:1.8}.sgd summary b{margin-right:4px}
.sgk{display:inline-block;padding:6px 16px;border-radius:99px;background:var(--rose);color:var(--bg);font-size:16px;line-height:1.5}
.sgh{margin:18px 0 0;font-size:14.5px}.sgh span{display:inline-block;padding:3px 13px;border:1px solid var(--rose);border-radius:99px;background:var(--rose-soft);color:var(--rose-ink);line-height:1.6}
.sgt{margin:8px 0 4px;line-height:1.85;font-size:14.5px}.sgt mark{background:var(--warn-soft);color:var(--ink);padding:0 2px;border-radius:3px}
.sgo{margin:0;padding-left:20px}.sgo li{margin:0 0 14px;line-height:1.7}.sgo li:last-child{margin:0}
.sgc{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr));gap:12px;align-items:start}
"""
