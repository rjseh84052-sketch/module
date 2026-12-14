"""문제 1 상품 목록 — 문제를 재현하는 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다."""

from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store

MAX_QUERIES = 8


class QueryCountTest(TestCase):
    def setUp(self):
        cache.clear()

    def open_list(self):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get("/products/")
        self.assertEqual(response.status_code, 200)
        return len(captured.captured_queries), response.content.count(b"data-product=")

    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow_with_products(self):
        category = make_category("대량", "bulk", 99)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category, stores)
        small, small_rows = self.open_list()
        make_products(20, category, stores)
        large, large_rows = self.open_list()
        self.assertEqual((small_rows, large_rows), (5, 25), f"화면 줄 수가 5개 · 25개여야 한다: {small_rows}줄 · {large_rows}줄")
        self.assertEqual(
            large, small,
            f"상품 {small_rows}개 → 쿼리 {small}개, 상품 {large_rows}개 → 쿼리 {large}개 ({large - small}개 증가). 증가가 0이어야 한다",
        )
        self.assertLessEqual(large, MAX_QUERIES, f"상품 {large_rows}개일 때 쿼리 {large}개 — {MAX_QUERIES}개 이하여야 한다")
