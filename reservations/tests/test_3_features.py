"""문제 3 픽업 예약 — 지킬 기능(회귀 테스트). 고치기 전에도 고친 뒤에도 모두 통과해야 한다.

맞다고 볼 결과는 업무 규칙(docs/rules-3.md)으로 정한 결과다. 지금 화면에 나온 결과를 베끼지 않았다.
확인은 화면의 결과 문구(#result-message)와 저장된 예약 · 알림 수로만 한다.
테스트 이름의 첫 토막(ok · rp2 …)이 harness/CONTRACT-3.md 「지킬 기능」 표의 번호다.

공통 조건: 본점 08:00~20:00 월요일 휴무, 지금 = 2026-12-01(화) 14:00 서울 시각, 상품 호두 깜빠뉴(본점 하루 한도 12개).
픽업 날짜는 화~토로 잡는다 — 월요일 · 일요일은 이번에 고칠 휴무 요일 판단(재현 테스트 C1)이 걸려 있다.
하루 한도를 세는 방식(같은 시각만 · 그날 전체)도 이번에 고칠 곳(C2)이라, 여기서는 「같은 시각」 예약만 겹치게 하고
한 테스트 안에서 받는 예약은 그날 합계도 한도를 넘지 않게 한다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
DONE = "예약 완료: 확인 번호 P"
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_RANGE = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."


class PickupTestCase(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("식빵", "bread", 1), price=4350, slug=SLUG)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    def go(self, date, time, quantity, store=None, slug=SLUG):
        with frozen_now(NOW):
            return reserve(self.client, store or self.store, slug, quantity, date, time)

    def already(self, when, quantity, store=None, product=None):
        Reservation.objects.create(store=store or self.store, product=product or self.product, quantity=quantity,
                                   pickup_at=at(when), created_at=at(NOW))

    def assertRejected(self, result, message, saved_before=None):
        self.assertEqual(result["message"], message)
        self.assertFalse(result["ok"])
        if saved_before is not None:
            self.assertEqual(saved_counts(), saved_before, "거절하면 아무것도 저장하지 않는다")

    def assertAccepted(self, result):
        self.assertTrue(result["message"].startswith(DONE), f"예약 완료여야 한다: 「{result['message']}」")


class OkTest(PickupTestCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_is_saved_with_one_notification(self):
        result = self.go("2026-12-02", "11:00", 2)  # E1
        self.assertAccepted(result)
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-002
    def test_ok_rejected_reservation_saves_nothing(self):
        result = self.go("2026-12-02", "11:00", 11)  # E7
        self.assertRejected(result, MSG_QUANTITY, {"reservations": 0, "notifications": 0})


class Rp2Test(PickupTestCase):
    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_closing_boundary_1930_accepted_and_1931_rejected(self):
        self.assertAccepted(self.go("2026-12-02", "19:30", 2))
        before = saved_counts()
        self.assertRejected(self.go("2026-12-02", "19:31", 2), MSG_HOURS, before)
        self.assertRejected(self.go("2026-12-02", "19:45", 2), MSG_HOURS, before)  # E4

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-002
    def test_rp2_opening_boundary_0800_accepted_and_0759_rejected(self):
        self.assertAccepted(self.go("2026-12-02", "08:00", 2))
        before = saved_counts()
        self.assertRejected(self.go("2026-12-02", "07:59", 2), MSG_HOURS, before)


class Rp3Test(PickupTestCase):
    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_two_hours_later_accepted_and_one_minute_short_rejected(self):
        self.assertAccepted(self.go("2026-12-01", "16:00", 2))  # 지금 14:00 + 2시간
        before = saved_counts()
        self.assertRejected(self.go("2026-12-01", "15:59", 2), MSG_LEAD, before)
        self.assertRejected(self.go("2026-12-01", "15:30", 2), MSG_LEAD, before)  # E5


class Rp4Test(PickupTestCase):
    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_seventh_day_accepted_and_eighth_day_rejected(self):
        self.assertAccepted(self.go("2026-12-08", "11:00", 2))  # 7일째(화)
        before = saved_counts()
        self.assertRejected(self.go("2026-12-09", "11:00", 2), MSG_RANGE, before)  # E6, 8일째

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-002
    def test_rp4_yesterday_is_rejected_and_today_is_accepted(self):
        self.assertRejected(self.go("2026-11-30", "11:00", 2), MSG_RANGE, {"reservations": 0, "notifications": 0})
        self.assertAccepted(self.go("2026-12-01", "17:00", 2))


class Rp5Test(PickupTestCase):
    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_one_and_ten_are_accepted(self):
        self.assertAccepted(self.go("2026-12-02", "11:00", 1))
        self.assertAccepted(self.go("2026-12-03", "11:00", 10))

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-002
    def test_rp5_zero_and_eleven_are_rejected(self):
        before = saved_counts()
        self.assertRejected(self.go("2026-12-02", "11:00", 0), MSG_QUANTITY, before)
        self.assertRejected(self.go("2026-12-02", "11:00", 11), MSG_QUANTITY, before)


class Rp6Test(PickupTestCase):
    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_filling_the_limit_exactly_is_accepted(self):
        self.already("2026-12-02 11:00", 10)
        self.assertAccepted(self.go("2026-12-02", "11:00", 2))  # 10 + 2 = 12

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-002
    def test_rp6_same_time_over_the_limit_is_rejected_with_remaining(self):
        self.already("2026-12-02 11:00", 10)
        before = saved_counts()
        result = self.go("2026-12-02", "11:00", 3)  # 10 + 3 = 13 > 12
        self.assertRejected(result, "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).", before)

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-003
    def test_rp6_default_limit_is_20_when_no_capacity_row(self):
        milk = make_product("우유 식빵", self.product.category, price=3000, slug="milk-bread")
        # 이 상품은 한도 행이 없다 → 기본 한도 20
        self.already("2026-12-02 11:00", 18, product=milk)
        before = saved_counts()
        self.assertRejected(self.go("2026-12-02", "11:00", 3, slug="milk-bread"),
                            "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).", before)
        self.assertAccepted(self.go("2026-12-02", "11:00", 2, slug="milk-bread"))  # 18 + 2 = 20

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-004
    def test_rp6_other_store_and_other_product_are_not_counted(self):
        other_store = make_pickup_store("강남점", opens=9, closes=21, closed_weekday=6)
        other_product = make_product("우유 식빵", self.product.category, price=3000, slug="milk-bread")
        self.already("2026-12-02 11:00", 10, store=other_store)
        self.already("2026-12-02 11:00", 10, product=other_product)
        self.assertAccepted(self.go("2026-12-02", "11:00", 10))  # 본점 · 호두 깜빠뉴는 0 + 10 ≤ 12


class PrioTest(PickupTestCase):
    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_quantity_before_date_range_and_hours(self):
        result = self.go("2026-12-09", "07:59", 11)  # 수량 + 8일째 + 영업시간 밖
        self.assertRejected(result, MSG_QUANTITY, {"reservations": 0, "notifications": 0})

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-002
    def test_prio_date_range_before_hours(self):
        result = self.go("2026-12-09", "07:59", 2)  # 8일째 + 영업시간 밖
        self.assertRejected(result, MSG_RANGE, {"reservations": 0, "notifications": 0})

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-003
    def test_prio_hours_before_two_hour_rule(self):
        result = self.go("2026-12-01", "07:59", 2)  # 영업시간 밖 + 이미 지난 시각
        self.assertRejected(result, MSG_HOURS, {"reservations": 0, "notifications": 0})

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-004
    def test_prio_two_hour_rule_before_daily_limit(self):
        self.already("2026-12-01 15:00", 10)
        before = saved_counts()
        result = self.go("2026-12-01", "15:00", 3)  # 2시간 안 + 한도 초과
        self.assertRejected(result, MSG_LEAD, before)

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-005
    def test_prio_date_range_before_closed_weekday(self):
        result = self.go("2026-12-14", "11:00", 2)  # 13일 뒤 월요일: 날짜 범위가 휴무보다 먼저
        self.assertRejected(result, MSG_RANGE, {"reservations": 0, "notifications": 0})
