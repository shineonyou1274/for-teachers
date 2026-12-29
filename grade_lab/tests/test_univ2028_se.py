"""부산·울산·경남 대학의 2028 교과 점수(원문 규칙) 검증. 학생·성적은 모두 가짜. 신라대는 시행계획에 실린 예시 계산 그대로."""
import sys
import unittest
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import admissions  # noqa: E402
import overview_html  # noqa: E402
import univ2028 as U  # noqa: E402
import univ2028_se as SE  # noqa: E402
import visuals  # noqa: E402
from tests.test_univ2028 import sem  # noqa: E402

K, M, E, S, C = "국어", "수학", "영어", "사회", "과학"
# 고2 2학기까지. (과목, 교과, 학점, 석차등급, 성취도)
FULL = [
    sem("고1 1학기", 1, 1, [("공통국어1", K, 4, 1, "A"), ("공통수학1", M, 4, 2, "A"), ("공통영어1", E, 4, 2, "B"), ("한국사1", S, 3, 3, "B"),
                         ("통합사회1", S, 3, 1, "A"), ("통합과학1", C, 3, 4, "C"), ("과학탐구실험1", C, 1, None, "A")]),
    sem("고1 2학기", 1, 2, [("공통국어2", K, 4, 2, "A"), ("공통수학2", M, 4, 3, "C"), ("공통영어2", E, 4, 2, "B"), ("한국사2", S, 3, 2, "A"),
                         ("통합사회2", S, 3, 2, "A"), ("통합과학2", C, 3, 3, "C")]),
    sem("고2 1학기", 2, 1, [("문학", K, 4, 3, "B"), ("대수", M, 4, 4, "D"), ("영어Ⅰ", E, 4, 1, "A"), ("세계사", S, 3, 2, "A"), ("물리학", C, 3, 5, "E"),
                         ("여행지리", S, 2, None, "B")]),
    sem("고2 2학기", 2, 2, [("주제 탐구 독서", K, 3, 2, "A"), ("역학과 에너지", C, 3, 3, "B"), ("금융과 경제생활", S, 2, None, "A")]),
]
# 석차등급 과목 19개: 1등급 3 · 2등급 8 · 3등급 5 · 4등급 2 · 5등급 1


class TestSoutheast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.by = U.build(FULL)["by"]

    def test_all_19(self):
        self.assertEqual(len(SE.CALCS), 19)
        names = {r["univ"]: {x["name"] for x in admissions.RULES if x["univ"] == r["univ"] and x["track"] == "학생부교과"} for r in admissions.RULES}
        for u in SE.CALCS:
            r = self.by[u]
            self.assertIn(r["status"], ("score", "avg"), u)
            self.assertLessEqual(set(r.get("cells", {})), names[u], u)      # 표의 전형 이름과 어긋나면 점수가 안 보인다
            self.assertTrue(overview_html.kyogwa_html(r))

    def test_silla_official_example(self):
        gs = [(1, K), (3, M), (2, E), (2, E), (3, S), (3, S), (4, C), (2, K), (4, M), (5, M), (3, E), (3, S), (2, S), (3, S)]
        r = U.build([sem("고1 1학기", 1, 1, [(f"과목{i}", a, 3, g, None) for i, (g, a) in enumerate(gs)])])["by"]["신라대"]
        self.assertEqual(r["score"], D("918.57"))

    def test_top_n(self):
        # 상위 12: 1×3 2×8 3×1 / 상위 14: 3×3 / 상위 15: 3×4
        self.assertEqual(self.by["신라대"]["score"], D("965.71"))        # (300+776+276)/14 × 10
        self.assertEqual(self.by["동의대"]["score"], D("660.00"))        # 180+360+120
        self.assertEqual(self.by["경남대"]["score"], D("1444.00"))       # 300+776+368
        self.assertEqual(self.by["창신대"]["score"], D("882.50"))        # (270+704+85)/12 × 10
        self.assertEqual(self.by["동서대"]["score"], D("980.00"))        # (300+784+288)/14 × 10
        self.assertEqual(self.by["부산외국어대"]["score"], D("882"))      # 1372/14 × 9
        self.assertEqual(dict(self.by["창신대"]["parts"])["CSU면접전형"].split()[0], "529.50/540")
        self.assertEqual(dict(self.by["동서대"]["parts"])["고교생활우수자(상위 10과목)"].split("/")[0], "786.00")   # 3×80+7×78
        self.assertEqual(dict(self.by["동서대"]["parts"])["학생부면접(상위 10과목)"].split("/")[0], "686.00")
        self.assertEqual(dict(self.by["동명대"]["parts"])["상위 14과목 평균"], "2.00등급 (14과목)")

    def test_ulsan(self):
        # 국 1·2·2, 수 2·3·4, 영 1·2·2, 사과 1·2·2 = 24/12 = 2등급. 800 − 700/16 = 756.25, 융합 A·B = 100
        r = self.by["울산대"]
        self.assertEqual(r["score"], D("856.25"))
        no = [dict(s, subjects=[x for x in s["subjects"] if x["grade"]]) for s in FULL]
        # 융합선택이 없으면 남은 과목(국 3, 사과 2·3·3·4·5)에서 2과목: 2등급 50 + 3등급 49
        self.assertEqual(U.build(no)["by"]["울산대"]["score"], D("855.25"))

    def test_ulsan_part(self):
        r = U.build([sem("고1 1학기", 1, 1, [("공통국어1", K, 4, 1, "A")])])["by"]["울산대"]
        self.assertEqual((r["status"], r["score"]), ("part", None))

    def test_donga(self):
        r = self.by["동아대"]
        # 국 1(4)·2(4)·주제탐구 A→1(3), 영 1·2·2(4씩), 수 2·3·4(4씩), 사과 1(3)·역학 B→2(3)·2(3)
        # (40+32+30 + 40+32+32 + 32+24+16 + 30+24+24)/44 × 12 + 880
        self.assertEqual(r["score"], D("977.09"))
        self.assertEqual(r["cells"]["교과성적우수자·교과진로우수자전형"], "977.09 / 1000")
        med = dict(r["parts"])["의예과 지역인재교과(국·영·수·과 전 과목)"]
        # 국 (400+398+392+298.5)/15 ×1.6, 영 (398+398+400)/12 ×1.6, 수 (398+392+320)/12 ×2.4, 과 (240+294+180+294)/12 ×2.4
        self.assertEqual(med, "741.84/800")

    def test_changwon(self):
        r = self.by["국립창원대"]
        p = dict(r["parts"])
        # 자연: 2학년 사회(세계사·융합 2과목)는 빠진다
        nat = 1000 * 4 + 977 * 4 + 977 * 4 + 925 * 3 + 1000 * 3 + 848 * 3 + 977 * 4 + 925 * 4 + 977 * 4 + 977 * 3 + 977 * 3 + 925 * 3 \
            + 925 * 4 + 848 * 4 + 1000 * 4 + 750 * 3 + 977 * 3 + 925 * 3
        self.assertEqual(p["자연"], f"{U.rnd(U.Fraction(nat, 63), 2)}/1000 (18과목)")
        self.assertIn("석차등급 없는 과목 2개", p["인문사회·예체능"])
        self.assertIn("자연", r["cells"]["글로컬인재전형"])

    def test_kyungsung(self):
        # 교과별 3과목: 1×3 2×7 3 4 = (300+672+92+88)/12, 상위 10: (300+672)/10
        c = self.by["경성대"]["cells"]
        self.assertTrue(c["일반계고교과전형"].startswith("96.00 / 100"))
        self.assertTrue(c["지역인재전형"].startswith("97.20 / 100"))
        self.assertIn("약학", c["지역인재전형"])

    def test_avg_reasons(self):
        self.assertEqual(self.by["국립부경대"]["label"], "산출식 미공개")
        self.assertIn("산출식 미공개", overview_html.kyogwa_html(self.by["국립부경대"]))
        self.assertIn("점수표 미공개", overview_html.kyogwa_html(self.by["가야대"]))
        self.assertEqual(dict(self.by["가야대"]["parts"])["상위 12과목 평균"], "1.83등급 (12과목)")
        # 부산가톨릭: 국 1·2 수 2·3 영 1·2 사과 1·2, 나머지 6 = 2등급 4개와 3등급 2개
        self.assertEqual(dict(self.by["부산가톨릭대"]["parts"])["14과목 평균"], "2.00등급 (14과목)")

    def test_few_subjects_not_padded(self):
        by = U.build([FULL[0]])["by"]                        # 등급 과목 6개: 1 2 2 3 1 4
        self.assertEqual(by["신라대"]["score"], D("951.67"))   # (200+194+92+85)/6 × 10. 5등급으로 채우지 않는다
        self.assertTrue(any("아직 6과목" in n and "5등급" in n for n in by["신라대"]["notes"]))
        self.assertTrue(any("영어" in n and "3과목이 안 되는" in n for n in by["경성대"]["notes"]))

    def test_no_grades(self):
        by = U.build([sem("고1 1학기", 1, 1, [("체육1", "체육", 2, None, "A")])])["by"]
        self.assertFalse(set(by) & set(SE.CALCS))

    def test_table_cells(self):
        g = [{"r": r, "lines": []} for r in admissions.RULES if r["track"] == "학생부교과"]
        rows = {(x["univ"], x["name"]): x["score"] for x in visuals.univ_rows({"groups": g}, {"by": self.by})}
        self.assertIn("856.25 / 900", rows["울산대", "지역교과전형"])
        self.assertIn("한의예", rows["동의대", "일반고교과전형"])
        self.assertIn("의예 741.84 / 800", rows["동아대", "지역인재교과전형"])
        self.assertIn("산출식 미공개", rows["국립부경대", "백경인재전형"])
        self.assertEqual(rows["부산외국어대", "일반고교과·일반고교과(성취도)·교과면접전형"], "882 / 900")
        self.assertIn("산출식 미공개", rows["국립부경대", "교과성적우수인재·지역혁신인재전형"])
        self.assertIn("—", rows["경남대", "체육교육과전형"])


if __name__ == "__main__":
    unittest.main()
