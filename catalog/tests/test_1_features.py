"""문제 1 상품 목록 — 지킬 기능(회귀 테스트). 고치기 전에도 고친 뒤에도 모두 통과해야 한다.

맞다고 볼 값은 업무 규칙(docs/rules-1.md)으로 계산한 값이다. 지금 화면에 나온 값을 베끼지 않았다.
확인은 화면에 보이는 글자(read_rows · 상세 화면의 별점 글자)로만 한다. 쿼리 모양 · 함수 이름은 보지 않는다.
테스트 이름의 첫 토막(r1 · r2 …)이 harness/CONTRACT-1.md 「지킬 기능」 표의 번호다.
"""

import re

from django.core.cache import cache
from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


class ListTestCase(TestCase):
    def setUp(self):
        cache.clear()  # 앞 테스트의 화면이 남아 있지 않게

    def rows(self, url="/products/"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, f"{url} 응답 {response.status_code}")
        return read_rows(response.content)

    def detail_rating(self, product):
        html = self.client.get(f"/products/{product.slug}/").content.decode("utf-8")
        found = DETAIL_RATING.search(html)
        self.assertIsNotNone(found, f"{product.name} 상세 화면에서 리뷰 별점을 찾지 못함")
        return " ".join(found.group(1).split())


class ActiveOnlyTest(ListTestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_inactive_product_is_hidden(self):
        cake = make_category("케이크", "cake", 1)
        for name in ["가 케이크", "나 케이크", "다 케이크", "라 케이크", "마 케이크"]:
            make_product(name, cake)
        make_product("판매중지 케이크", cake, is_active=False)  # 가나다순으로 중간에 끼면 걸러지지 않은 코드가 드러난다
        shown = names(self.rows())
        self.assertEqual(shown, ["가 케이크", "나 케이크", "다 케이크", "라 케이크", "마 케이크"],
                         f"판매 중 5개 + 판매 중지 1개 → 5줄이어야 하는데 {len(shown)}줄: {shown}")

    # 판매 중인 상품만 목록에 보인다
    def test_r1_inactive_product_is_hidden_in_category_filter(self):
        cake = make_category("케이크", "cake", 1)
        make_product("딸기 케이크", cake)
        make_product("판매중지 케이크", cake, is_active=False)
        shown = names(self.rows("/products/?category=cake"))
        self.assertEqual(shown, ["딸기 케이크"], f"종류를 골라도 판매 중지 상품은 안 보여야 한다: {shown}")


class OrderTest(ListTestCase):
    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        bread = make_category("식빵", "bread", 2)  # 종류 순서(2)와 다르게 먼저 등록
        cake = make_category("케이크", "cake", 1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        shown = names(self.rows())
        # 케이크(1) 안에서 녹차 롤 < 호두 롤, 그 뒤 식빵(2). 이름만으로 정렬하면 우유 식빵이 호두 롤 앞에 온다
        self.assertEqual(shown, ["녹차 롤", "호두 롤", "우유 식빵"], f"나열 순서가 다르다: {shown}")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_filter_keeps_only_that_category_in_name_order(self):
        bread = make_category("식빵", "bread", 2)
        cake = make_category("케이크", "cake", 1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        shown = names(self.rows("/products/?category=cake"))
        self.assertEqual(shown, ["녹차 롤", "호두 롤"], f"종류를 고르면 그 종류만 이름순으로: {shown}")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_row_shows_its_own_category(self):
        bread = make_category("식빵", "bread", 2)
        cake = make_category("케이크", "cake", 1)
        make_product("우유 식빵", bread)
        make_product("녹차 롤", cake)
        rows = by_name(self.rows())
        self.assertEqual((rows["녹차 롤"]["category"], rows["우유 식빵"]["category"]), ("케이크", "식빵"),
                         "줄마다 자기 종류 이름이 보여야 한다")


class IngredientsTest(ListTestCase):
    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_sorted_without_more(self):
        cake = make_category("케이크", "cake", 1)
        make_product("딸기 케이크", cake, ingredients=["설탕", "달걀", "버터"])  # 설탕 · 달걀 · 버터 순으로 등록
        text = self.rows()[0]["ingredients"]
        self.assertEqual(text, "달걀, 버터, 설탕", f"딱 3개면 「외 N개」 없이 가나다순: {text!r}")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients_first_three_sorted_and_more_one(self):
        cake = make_category("케이크", "cake", 1)
        make_product("딸기 케이크", cake, ingredients=["호두", "버터", "밀가루", "설탕"])
        text = self.rows()[0]["ingredients"]
        self.assertEqual(text, "밀가루, 버터, 설탕 외 1개", f"4개면 가나다순 3개 + 외 1개: {text!r}")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_five_ingredients_more_two(self):
        cake = make_category("케이크", "cake", 1)
        make_product("딸기 케이크", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        text = self.rows()[0]["ingredients"]
        self.assertEqual(text, "달걀, 밀가루, 버터 외 2개", f"5개면 가나다순 3개 + 외 2개: {text!r}")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_each_row_has_its_own_ingredients(self):
        cake = make_category("케이크", "cake", 1)
        make_product("가 케이크", cake, ingredients=["호두"])
        make_product("나 케이크", cake, ingredients=["설탕", "버터"])
        rows = by_name(self.rows())
        self.assertEqual((rows["가 케이크"]["ingredients"], rows["나 케이크"]["ingredients"]), ("호두", "버터, 설탕"),
                         "줄마다 자기 재료만 보여야 한다(다른 상품의 재료가 섞이면 안 된다)")


class StockTest(ListTestCase):
    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_sums_open_stores_only(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam, suwon = make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)
        # 리뷰를 함께 둔다: 재고와 리뷰를 한꺼번에 묶어 세다가 합계가 부풀려지는 실수도 잡는다
        make_product("딸기 케이크", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)], reviews=[4, 5])
        stock = self.rows()[0]["stock"]
        self.assertEqual(stock, "7개", f"영업 매장 3 + 4 = 7개(휴업 10개 제외): {stock!r}")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_closed_store_only_is_soldout(self):
        cake = make_category("케이크", "cake", 1)
        main, suwon = make_store("본점"), make_store("수원점", is_open=False)
        make_product("딸기 케이크", cake, stocks=[(main, 0), (suwon, 5)])
        stock = self.rows()[0]["stock"]
        self.assertEqual(stock, "품절", f"영업 매장 0 + 휴업 5 → 품절: {stock!r}")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_zero_is_soldout_and_one_is_shown(self):
        cake = make_category("케이크", "cake", 1)
        main = make_store("본점")
        make_product("가 케이크", cake, stocks=[(main, 0)])
        make_product("나 케이크", cake, stocks=[(main, 1)])
        rows = by_name(self.rows())
        self.assertEqual((rows["가 케이크"]["stock"], rows["나 케이크"]["stock"]), ("품절", "1개"),
                         "재고 0개는 품절, 1개는 「1개」(경계의 양쪽)")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_each_row_has_its_own_stock(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        make_product("가 케이크", cake, stocks=[(main, 2), (gangnam, 3)])
        make_product("나 케이크", cake, stocks=[(main, 9)])
        make_product("다 케이크", cake)  # 재고 정보 없음
        rows = by_name(self.rows())
        self.assertEqual([rows[n]["stock"] for n in ["가 케이크", "나 케이크", "다 케이크"]], ["5개", "9개", "품절"],
                         "줄마다 자기 재고만 합쳐야 한다(재고 정보가 없으면 품절)")


class RatingTest(ListTestCase):
    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rounds_half_up_and_excludes_hidden(self):
        cake = make_category("케이크", "cake", 1)
        make_product("딸기 케이크", cake, reviews=[4, 4, 5, 4, (1, True)])
        rating = self.rows()[0]["rating"]
        # (4 + 4 + 5 + 4) ÷ 4 = 4.25 → 둘째 자리에서 반올림 4.3, 숨김 1점은 평균에도 리뷰 수에도 넣지 않는다
        self.assertEqual(rating, "4.3 (4)", f"공개 4·4·5·4 + 숨김 1 → 4.3 (4): {rating!r}")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_reviews(self):
        cake = make_category("케이크", "cake", 1)
        make_product("딸기 케이크", cake)
        rating = self.rows()[0]["rating"]
        self.assertEqual(rating, "리뷰 없음", f"리뷰 0개 → 리뷰 없음: {rating!r}")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_only_hidden_reviews_is_no_reviews(self):
        cake = make_category("케이크", "cake", 1)
        make_product("딸기 케이크", cake, reviews=[(1, True), (2, True)])
        rating = self.rows()[0]["rating"]
        self.assertEqual(rating, "리뷰 없음", f"보이는 리뷰가 없으면 리뷰 없음: {rating!r}")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_review(self):
        cake = make_category("케이크", "cake", 1)
        make_product("딸기 케이크", cake, reviews=[5])
        rating = self.rows()[0]["rating"]
        self.assertEqual(rating, "5.0 (1)", f"공개 리뷰 1개(5점) → 5.0 (1): {rating!r}")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_each_row_has_its_own_rating(self):
        cake = make_category("케이크", "cake", 1)
        make_product("가 케이크", cake, reviews=[5])
        make_product("나 케이크", cake, reviews=[2, 3])
        make_product("다 케이크", cake)
        rows = by_name(self.rows())
        self.assertEqual([rows[n]["rating"] for n in ["가 케이크", "나 케이크", "다 케이크"]],
                         ["5.0 (1)", "2.5 (2)", "리뷰 없음"], "줄마다 자기 리뷰로만 계산해야 한다")


class LinkTest(ListTestCase):
    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("딸기 케이크", cake, slug="cake-001")
        row = self.rows()[0]
        self.assertEqual(row["href"], "/products/cake-001/", f"링크가 상세 주소가 아니다: {row['href']!r}")
        response = self.client.get(row["href"])
        self.assertEqual(response.status_code, 200)
        self.assertIn(product.name, response.content.decode("utf-8"))


class FreshnessTest(ListTestCase):
    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_shows_on_next_request(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("딸기 케이크", cake, stocks=[(main, 3), (gangnam, 4)])
        self.assertEqual(self.rows()[0]["stock"], "7개")  # 3 + 4
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        stock = self.rows()[0]["stock"]
        self.assertEqual(stock, "12개", f"본점 재고 3 → 8로 바꾼 뒤 새로 고침 → 12개(8 + 4): {stock!r}")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_shows_on_next_request(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("딸기 케이크", cake, reviews=[4, 5])
        self.assertEqual(self.rows()[0]["rating"], "4.5 (2)")  # (4 + 5) ÷ 2
        Review.objects.filter(product=product, rating=5).update(is_hidden=True)
        rating = self.rows()[0]["rating"]
        self.assertEqual(rating, "4.0 (1)", f"5점 리뷰를 숨긴 뒤 새로 고침 → 4.0 (1): {rating!r}")
        Review.objects.create(product=product, rating=2)
        rating = self.rows()[0]["rating"]
        self.assertEqual(rating, "3.0 (2)", f"2점 리뷰를 더한 뒤 새로 고침 → 3.0 (2): {rating!r}")


class DetailRatingTest(ListTestCase):
    # 상품 상세의 별점은 목록과 같은 값이다
    def test_r8_detail_matches_list_with_hidden_excluded(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("딸기 케이크", cake, reviews=[4, 4, 5, 4, (1, True)])
        # (4 + 4 + 5 + 4) ÷ 4 = 4.25 → 4.3, 숨김 1점 제외
        self.assertEqual(self.detail_rating(product), "4.3 (4)", "상세의 별점이 규칙값과 다르다")
        self.assertEqual(self.rows()[0]["rating"], self.detail_rating(product), "목록과 상세의 별점이 서로 다르다")

    # 상품 상세의 별점은 목록과 같은 값이다
    def test_r8_detail_no_reviews(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("딸기 케이크", cake)
        self.assertEqual(self.detail_rating(product), "리뷰 없음")
        self.assertEqual(self.rows()[0]["rating"], "리뷰 없음")

    # 상품 상세의 별점은 목록과 같은 값이다
    def test_r8_detail_single_review(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("딸기 케이크", cake, reviews=[5])
        self.assertEqual(self.detail_rating(product), "5.0 (1)")
        self.assertEqual(self.rows()[0]["rating"], "5.0 (1)")

    # 상품 상세의 별점은 목록과 같은 값이다
    def test_r8_detail_only_hidden_reviews(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("딸기 케이크", cake, reviews=[(1, True)])
        self.assertEqual(self.detail_rating(product), "리뷰 없음", "숨김 리뷰만 있으면 상세도 리뷰 없음")

    # 상품 상세의 별점은 목록과 같은 값이다
    def test_r8_detail_shows_its_own_product_rating(self):
        cake = make_category("케이크", "cake", 1)
        first = make_product("가 케이크", cake, reviews=[5])
        second = make_product("나 케이크", cake, reviews=[2, 3])
        self.assertEqual((self.detail_rating(first), self.detail_rating(second)), ("5.0 (1)", "2.5 (2)"),
                         "상세는 그 상품의 리뷰로만 계산해야 한다")
