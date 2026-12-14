"""문제 2 회원가 — 지킬 기능(회귀 테스트). 고치기 전에도 고친 뒤에도 모두 통과해야 한다.

맞다고 볼 금액은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 지금 화면에 나온 값을 베끼지 않았다.
확인은 화면에 보이는 글자(목록 표 · 상세 · 장바구니 · 주문 완료 · 헤더 배너)로만 한다. 쿼리 모양 · 함수 이름은 보지 않는다.
테스트 이름의 첫 토막(p1 · p2 …)이 harness/CONTRACT-2.md 「지킬 기능」 표의 번호다.
할인율은 테스트 안에서 10%로 못 박는다(운영팀이 설정값을 바꿔도 이 테스트는 흔들리지 않게).

장바구니 단가가 상세와 다른 알려진 버그(끝자리 5 이상일 때 반올림)는 재현 테스트 C1이 맡는다.
그래서 여기서 장바구니의 금액을 정답과 비교하는 곳은 그 버그가 드러나지 않는 정가(끝자리가 없거나 1)만 쓰고,
끝자리가 5인 정가(4,350원)는 장바구니 줄 금액이 「자기 단가 × 수량」인지만 본다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pages import read_rows
from catalog.tests.pricing_flow import _rows, _text, set_tier

RATES_10 = {"basic": 0, "gold": 10}


def won(amount):
    return f"{amount:,}원"


def amount(text):
    return int(text.replace(",", "").replace("원", ""))


@override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
class PricingTestCase(TestCase):
    def setUp(self):
        self.category = make_category("식빵", "bread", 1)

    def product(self, price, slug=None, name=None):
        slug = slug or f"item-{price}"
        return make_product(name or f"상품 {price}", self.category, price=price, slug=slug)

    def list_price(self, slug):
        """목록 화면에 보이는 그 상품의 금액(회원가 칸이 있으면 회원가, 없으면 정가)."""
        html = self.client.get("/products/").content.decode("utf-8")
        row = next(r for r in read_rows(html) if r["slug"] == slug)
        return row.get("member_price") or row["price"]

    def detail_price(self, slug):
        html = self.client.get(f"/products/{slug}/").content.decode("utf-8")
        return _text(html, "member-price") or _text(html, "list-price")

    def shop(self, tier, lines):
        """등급을 고르고 [(slug, 수량), …]를 담아 장바구니를 연 뒤 주문까지 하고, 두 화면의 금액을 읽는다."""
        set_tier(self.client, tier)
        self.client.post("/cart/clear/")
        for slug, quantity in lines:
            self.client.post(f"/cart/add/{slug}/", {"quantity": quantity})
        cart = self.client.get("/cart/").content.decode("utf-8")
        order = self.client.post("/order/", follow=True).content.decode("utf-8")
        return {
            "cart": {r["slug"]: r for r in _rows(cart, "data-line")},
            "cart_total": _text(cart, "cart-total"),
            "order": {r["slug"]: r for r in _rows(order, "data-line")},
            "order_total": _text(order, "order-total"),
            "banner": _text(cart, "member-banner"),
        }


class BasicPriceTest(PricingTestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price_on_every_screen(self):
        self.product(4350, "walnut-campagne")
        set_tier(self.client, "basic")
        seen = self.shop("basic", [("walnut-campagne", 1)])
        self.assertEqual(
            (self.list_price("walnut-campagne"), self.detail_price("walnut-campagne"),
             seen["cart"]["walnut-campagne"]["unit_price"], seen["order"]["walnut-campagne"]["unit_price"]),
            ("4,350원",) * 4,
            "일반 등급, 정가 4,350원 → 목록 · 상세 · 장바구니 · 주문 단가가 모두 4,350원이어야 한다",
        )

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-002
    def test_p1_basic_keeps_list_price_with_tail_and_no_banner(self):
        self.product(2995, "tail-item")
        seen = self.shop("basic", [("tail-item", 3)])
        line = seen["cart"]["tail-item"]
        order = seen["order"]["tail-item"]
        self.assertEqual((line["unit_price"], line["line_total"], seen["cart_total"]), ("2,995원", "8,985원", "8,985원"),
                         f"일반 등급, 정가 2,995원 3개 → 장바구니 단가 · 줄 금액 · 합계가 2,995원 · 8,985원 · 8,985원이어야 한다: {line}, {seen['cart_total']}")
        self.assertEqual((order["unit_price"], order["line_total"], seen["order_total"]), ("2,995원", "8,985원", "8,985원"),
                         f"주문 단가 · 줄 금액 · 주문 금액이 2,995원 · 8,985원 · 8,985원이어야 한다: {order}, {seen['order_total']}")
        self.assertEqual(seen["banner"], "", f"일반 등급에는 골드 할인 배너가 없어야 한다: 「{seen['banner']}」")


class GoldPriceTest(PricingTestCase):
    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_cuts_tail_five_on_list_detail_and_order(self):
        self.product(4350, "walnut-campagne")
        seen = self.shop("gold", [("walnut-campagne", 1)])  # 4,350 × 90 ÷ 100 = 3,915 → 3,910 (반올림하면 3,920)
        self.assertEqual(
            (self.list_price("walnut-campagne"), self.detail_price("walnut-campagne"),
             seen["order"]["walnut-campagne"]["unit_price"]),
            ("3,910원",) * 3,
            "골드 10%, 정가 4,350원 → 3,915원에서 10원 미만을 버린 3,910원이 목록 · 상세 · 주문 단가에 보여야 한다",
        )

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-002
    def test_p2_gold_price_without_tail_is_same_on_every_screen(self):
        self.product(5000, "even-item")
        seen = self.shop("gold", [("even-item", 1)])  # 5,000 × 90 ÷ 100 = 4,500, 버릴 끝자리 없음
        self.assertEqual(
            (self.list_price("even-item"), self.detail_price("even-item"),
             seen["cart"]["even-item"]["unit_price"], seen["order"]["even-item"]["unit_price"]),
            ("4,500원",) * 4,
            "골드 10%, 정가 5,000원 → 목록 · 상세 · 장바구니 · 주문 단가가 모두 4,500원이어야 한다",
        )

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-003
    def test_p2_gold_price_tail_one_is_cut_on_every_screen(self):
        self.product(2990, "tail-one")
        seen = self.shop("gold", [("tail-one", 1)])  # 2,990 × 90 ÷ 100 = 2,691 → 2,690
        self.assertEqual(
            (self.list_price("tail-one"), self.detail_price("tail-one"),
             seen["cart"]["tail-one"]["unit_price"], seen["order"]["tail-one"]["unit_price"]),
            ("2,690원",) * 4,
            "골드 10%, 정가 2,990원 → 2,691원에서 10원 미만을 버린 2,690원이 네 화면에 보여야 한다",
        )

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-004
    def test_p2_gold_price_tail_nine_is_cut_on_list_detail_and_order(self):
        self.product(2110, "tail-nine")
        seen = self.shop("gold", [("tail-nine", 1)])  # 2,110 × 90 ÷ 100 = 1,899 → 1,890 (반올림하면 1,900)
        self.assertEqual(
            (self.list_price("tail-nine"), self.detail_price("tail-nine"), seen["order"]["tail-nine"]["unit_price"]),
            ("1,890원",) * 3,
            "골드 10%, 정가 2,110원 → 1,899원에서 10원 미만을 버린 1,890원이 목록 · 상세 · 주문 단가에 보여야 한다",
        )


class TotalTest(PricingTestCase):
    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_cart_lines_and_total(self):
        self.product(5000, "even-item")
        self.product(2990, "tail-one")
        seen = self.shop("gold", [("even-item", 1), ("tail-one", 2)])
        rows = {slug: (r["unit_price"], r["line_total"]) for slug, r in seen["cart"].items()}
        self.assertEqual(rows, {"even-item": ("4,500원", "4,500원"), "tail-one": ("2,690원", "5,380원")},
                         f"골드: 4,500원 × 1 = 4,500원, 2,690원 × 2 = 5,380원이어야 한다: {rows}")
        self.assertEqual(seen["cart_total"], "9,880원", f"장바구니 합계는 4,500 + 5,380 = 9,880원이어야 한다: {seen['cart_total']}")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_order_lines_and_total(self):
        self.product(4350, "walnut-campagne")
        self.product(5000, "even-item")
        seen = self.shop("gold", [("walnut-campagne", 2), ("even-item", 1)])
        rows = {slug: (r["unit_price"], r["line_total"]) for slug, r in seen["order"].items()}
        self.assertEqual(rows, {"walnut-campagne": ("3,910원", "7,820원"), "even-item": ("4,500원", "4,500원")},
                         f"골드: 3,910원 × 2 = 7,820원, 4,500원 × 1 = 4,500원이어야 한다: {rows}")
        self.assertEqual(seen["order_total"], "12,320원", f"주문 금액은 7,820 + 4,500 = 12,320원이어야 한다: {seen['order_total']}")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-003
    def test_p3_cart_line_is_its_displayed_unit_times_quantity(self):
        self.product(4350, "walnut-campagne")
        seen = self.shop("gold", [("walnut-campagne", 2)])
        row = seen["cart"]["walnut-campagne"]
        unit, line = amount(row["unit_price"]), amount(row["line_total"])
        self.assertEqual(line, unit * 2, f"줄 금액은 보이는 단가 × 수량이어야 한다: 단가 {unit:,}원 × 2 → 줄 금액 {line:,}원")
        self.assertEqual(amount(seen["cart_total"]), line, f"합계는 줄 금액의 합이어야 한다: 줄 금액 {line:,}원 → 합계 {seen['cart_total']}")


class BannerTest(PricingTestCase):
    def screens(self, tier):
        """머리글이 보이는 여섯 화면에서 읽은 배너 문구 {화면: 문구}."""
        from catalog.models import Order

        self.product(4350, "walnut-campagne")
        self.shop(tier, [("walnut-campagne", 1)])  # 주문 완료 화면까지 만든다
        order_id = Order.objects.order_by("-id").first().id
        pages = {"홈": "/", "상품 목록": "/products/", "상품 상세": "/products/walnut-campagne/", "장바구니": "/cart/",
                 "주문 완료": f"/order/{order_id}/", "픽업 예약": "/reservations/new/"}
        return {name: _text(self.client.get(url).content.decode("utf-8"), "member-banner") for name, url in pages.items()}

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_matches_gold_rate_on_every_screen(self):
        found = self.screens("gold")
        self.assertEqual(found, {name: "골드 회원 10% 할인" for name in found},
                         f"골드 할인율 10% → 모든 화면의 배너가 「골드 회원 10% 할인」이어야 한다: {found}")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-002
    def test_p4_basic_has_no_banner_on_any_screen(self):
        found = self.screens("basic")
        self.assertEqual(found, {name: "" for name in found}, f"일반 등급에는 어느 화면에도 배너가 없어야 한다: {found}")


class TierChoiceTest(PricingTestCase):
    def selected(self, url="/products/"):
        html = self.client.get(url).content.decode("utf-8")
        return [tier for tier in ("basic", "gold") if f'<option value="{tier}" selected>' in html]

    # 기능: 머리글에서 회원 등급을 고르면 모든 화면에 그 등급이 적용된다 (S1) · F-COMMON-001 · T-COMMON-001-FUNC-001
    def test_s1_tier_choice_applies_to_every_screen(self):
        self.product(4350, "walnut-campagne")
        urls = ["/", "/products/", "/products/walnut-campagne/", "/cart/", "/reservations/new/"]
        self.assertEqual([self.selected(url) for url in urls], [["basic"]] * 5, "처음에는 모든 화면에서 일반 등급이 골라져 있어야 한다")
        set_tier(self.client, "gold")
        self.assertEqual([self.selected(url) for url in urls], [["gold"]] * 5, "골드를 고르면 모든 화면에서 골드가 골라져 있어야 한다")
        set_tier(self.client, "basic")
        self.assertEqual([self.selected(url) for url in urls], [["basic"]] * 5, "일반으로 되돌리면 모든 화면에서 일반이 골라져 있어야 한다")

    # 기능: 머리글에서 회원 등급을 고르면 모든 화면에 그 등급이 적용된다 (S1) · F-COMMON-001 · T-COMMON-001-FUNC-002
    def test_s1_unknown_tier_is_ignored(self):
        set_tier(self.client, "gold")
        self.client.post("/member/tier/", {"tier": "platinum", "next": "/"})
        self.assertEqual(self.selected(), ["gold"], "알 수 없는 등급을 보내도 지금 등급(골드)이 그대로여야 한다")
