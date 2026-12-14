"""회원 등급별 할인율과 회원가 계산. 목록 · 상세 · 장바구니 · 주문 · 헤더 배너가 모두 여기를 쓴다.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
    {{ member_tier|discount_rate }}

할인율은 운영 설정에서 이 파일 한 곳에서만 읽는다(업무 규칙 docs/rules-2.md 제약 1 · 2).
"""

from django import template
from django.conf import settings

register = template.Library()


@register.filter
def discount_rate(tier):
    """회원 등급의 할인율(%)."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 화면에 보일 단가(원)를 계산한다. 할인이 없는 등급은 정가 그대로다."""
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10  # 10원 미만 버림
