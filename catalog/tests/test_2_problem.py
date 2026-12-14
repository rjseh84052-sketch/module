"""문제 2 회원가 — 문제를 재현하는 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.

C1: 골드 회원에게 장바구니 단가가 상세 회원가와 달라지는 문제(끝자리 5를 반올림)
G1: 할인율 설정만 바꾸면 다섯 화면이 모두 따라가지 않는 문제 (할인율 15%는 테스트 안에서만 덮어쓴다)
G2: 할인율을 설정 한 곳에서만 읽고, 화면 코드에 할인 숫자를 적지 않는다
G1 · G2는 harness/problems/p2_member_price.py의 follow_report · source_report로 잰다(측정과 같은 잣대).
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class PricingProblemTestCase(TestCase):
    def setUp(self):
        category = make_category("식빵", "bread", 1)
        make_product("호두 깜빠뉴", category, price=4350, slug="walnut-campagne")

    def gold_screens(self):
        return screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")


@override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 10})
class CartMatchesDetailTest(PricingProblemTestCase):
    # 장바구니 단가도 상세 화면의 회원가와 같다
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_equals_detail_price_and_cart_total_equals_order_total(self):
        seen = self.gold_screens()
        self.assertEqual(
            seen["cart_unit"], seen["detail"],
            f"골드, 호두 깜빠뉴 2개 → 상세 회원가 {seen['detail']}, 장바구니 단가 {seen['cart_unit']}: 같아야 한다",
        )
        self.assertEqual(
            seen["cart_total"], seen["order_total"],
            f"골드, 호두 깜빠뉴 2개 → 장바구니 합계 {seen['cart_total']}, 주문 금액 {seen['order_total']}: 같아야 한다",
        )


class SettingFollowTest(PricingProblemTestCase):
    # 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다
    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_five_screens_follow_the_rate_setting(self):
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            report = follow_report(self.gold_screens())
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(following, len(report), describe_follow(report))


class SettingSourceTest(PricingProblemTestCase):
    # 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다
    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_is_read_from_one_setting_and_no_literal_in_screen_code(self):
        found = source_report()
        self.assertEqual(
            (len(found["setting_reads"]), len(found["literals"])), (1, 0),
            f"설정 참조 {len(found['setting_reads'])}곳 · 하드코딩 {len(found['literals'])}곳 (1곳 · 0곳이어야 한다): "
            f"참조 {found['setting_reads']}, 하드코딩 {found['literals']}",
        )
