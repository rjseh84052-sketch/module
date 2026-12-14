"""문제 3 픽업 예약 — 문제를 재현하는 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.

C1: 휴무 요일 판단 — 월요일(휴무)은 거절하고 일요일은 받는다(요일 번호가 하루씩 어긋난 문제)
C2: 하루 한도 — 같은 서울 날짜의 예약은 시각이 달라도 합산한다(픽업 일시가 같은 예약만 더하는 문제)
맞다고 볼 결과는 업무 규칙(docs/rules-3.md)으로 정한 결과다.
고치기 전에도 우연히 통과하는 경우(한도를 딱 채움 · 다른 날은 세지 않음)는 고친 뒤에도 그대로여야 해서 함께 둔다.
공통 조건: 지금 = 2026-12-01(화) 14:00 서울 시각, 본점 08:00~20:00 월요일 휴무, 호두 깜빠뉴 본점 하루 한도 12개.
"""

from reservations.tests.flow import make_pickup_store, saved_counts
from reservations.tests.test_3_features import DONE, PickupTestCase

NONE_SAVED = {"reservations": 0, "notifications": 0}
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_OVER_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class ClosedWeekdayTest(PickupTestCase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_monday_is_rejected_with_closed_message(self):
        result = self.go("2026-12-07", "11:00", 2)  # E2: 월요일
        self.assertRejected(result, MSG_CLOSED, NONE_SAVED)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_sunday_is_accepted(self):
        result = self.go("2026-12-06", "11:00", 2)  # E3: 일요일은 본점 휴무가 아니다
        self.assertAccepted(result)
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-003
    def test_c1_closed_weekday_comes_before_opening_hours(self):
        result = self.go("2026-12-07", "07:59", 2)  # 월요일 + 영업시간 밖 → 제약 1: 휴무가 먼저
        self.assertRejected(result, MSG_CLOSED, NONE_SAVED)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-004
    def test_c1_other_store_follows_its_own_closed_weekday(self):
        other = make_pickup_store("강남점", opens=9, closes=21, closed_weekday=6)  # 일요일 휴무
        rejected = self.go("2026-12-06", "11:00", 2, store=other)  # 일요일
        self.assertRejected(rejected, "선택한 날(일요일)은 강남점 휴무일입니다.", NONE_SAVED)
        self.assertAccepted(self.go("2026-12-05", "11:00", 2, store=other))  # 토요일


class DailyLimitTest(PickupTestCase):
    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_other_time_same_day_over_the_limit_is_rejected(self):
        self.already("2026-12-02 11:00", 10)
        before = saved_counts()
        result = self.go("2026-12-02", "12:00", 3)  # E8: 10 + 3 = 13 > 12
        self.assertRejected(result, MSG_OVER_2, before)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-002
    def test_c2_other_time_same_day_filling_the_limit_exactly_is_accepted(self):
        self.already("2026-12-02 11:00", 10)
        self.assertAccepted(self.go("2026-12-02", "12:00", 2))  # E9: 10 + 2 = 12

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-003
    def test_c2_reservation_on_another_date_is_not_counted(self):
        self.already("2026-12-03 11:00", 10)
        self.assertAccepted(self.go("2026-12-02", "12:00", 10))  # 0 + 10 ≤ 12

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-004
    def test_c2_several_earlier_times_are_added_together(self):
        self.already("2026-12-02 09:00", 4)
        self.already("2026-12-02 11:00", 4)
        before = saved_counts()
        result = self.go("2026-12-02", "15:00", 5)  # 4 + 4 + 5 = 13 > 12, 남은 4개
        self.assertRejected(result, "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 4개).", before)
        self.assertAccepted(self.go("2026-12-02", "15:00", 4))  # 4 + 4 + 4 = 12

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-005
    def test_c2_early_morning_seoul_reservation_counts_on_its_seoul_date(self):
        self.already("2026-12-02 08:00", 10)  # 서울 12-02 08:00 = UTC 12-01 23:00 (UTC 날짜로는 전날)
        before = saved_counts()
        result = self.go("2026-12-02", "19:00", 3)
        self.assertRejected(result, MSG_OVER_2, before)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-006
    def test_c2_reservation_after_utc_midnight_does_not_count_on_the_previous_seoul_date(self):
        self.already("2026-12-03 08:00", 10)  # 서울 12-03 08:00 = UTC 12-02 23:00 — 서울 날짜는 12-03
        self.assertAccepted(self.go("2026-12-02", "19:00", 10))  # 12-02 한도에는 0 + 10 ≤ 12
