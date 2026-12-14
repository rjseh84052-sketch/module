"""문제 2 ID 검사 — FEATURE_MAP.md와 문제 2 테스트 주석의 ID가 규칙대로고 서로 맞는가.

테스트 칸이 빈 행(테스트 전 기능)은 건너뛴다. 공통 로직은 catalog/tests/ids.py.
"""

from django.test import SimpleTestCase

from catalog.tests import ids

PROBLEM = 2


def report(problems):
    return f"{len(problems)}곳이 어긋난다:\n  " + "\n  ".join(problems)


class IdTest(SimpleTestCase):
    def setUp(self):
        self.rows = ids.parse_map()

    def test_ids_format(self):
        problems = ids.check_format(self.rows)
        self.assertEqual(problems, [], report(problems))

    def test_ids_unique(self):
        problems = ids.check_duplicates(self.rows)
        self.assertEqual(problems, [], report(problems))

    def test_ids_map_matches_test_comments(self):
        problems = ids.check_comments(PROBLEM, self.rows)
        self.assertEqual(problems, [], report(problems))
