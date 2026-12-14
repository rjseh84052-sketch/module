# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다른 이유

코드는 고치지 않았다. 근거는 직접 열어 본 코드, `harness\measure.py 2 --label repro`의 측정값, 파이썬으로 따로 계산해 본 값(표시한 곳)이다.

## 1. 화면별로 금액을 만드는 곳 (호두 깜빠뉴 정가 4,350원, 골드 10%)

업무 규칙(P2): 4,350 × (100 − 10) ÷ 100 = 3,915 → **10원 미만 버림 → 3,910원**.

| 화면 | 위치 | 계산 | 결과 | 설정을 읽나 |
|---|---|---|---|---|
| 목록 | `templates/catalog/product_list.html:22` → `catalog/templatetags/member.py:14-18` | `rate = settings.MEMBER_DISCOUNT_RATES[tier]`(:16) → `4350 * 90 // 100 = 3915`(:17) → `3915 - 3915 % 10 = 3910`(:18, 버림) | 3,910원 | 예(`member.py:16`) |
| 상세 | `catalog/shop_views.py:14-19`, 표시 `templates/catalog/product_detail.html:9` | 같은 식을 뷰 안에 한 벌 더 적었다: `settings.MEMBER_DISCOUNT_RATES[tier]`(:17) → `4350 * 90 // 100 = 3915`(:18) → `3915 - 3915 % 10 = 3910`(:19) | 3,910원 | 예(`shop_views.py:17`) |
| 장바구니 | `catalog/shop_views.py:59-75` | `if tier == "gold"`(:68)이면 `int(Decimal(product.price * 0.9).quantize(Decimal("1E1"), rounding=ROUND_HALF_UP))`(:70). `4350 * 0.9 = 3915.0`(실수), `Decimal(3915.0) = 3915`, `quantize(1E1, ROUND_HALF_UP)`은 **10의 자리로 반올림**이라 3915 → `3.92E+3` → **3920**. 줄 금액 = 3,920 × 2 = 7,840(:73), 합계 7,840(:74) | 3,920원 / 7,840원 | 아니오(`0.9` 직접) |
| 주문 | `catalog/shop_views.py:78-101` | `int(product.price * 0.9) // 10 * 10`(:92) = `int(3915.0) // 10 * 10` = 3910 (버림). 줄 금액 3,910 × 2 = 7,820(:95), 합계 7,820(:98) | 3,910원 / 7,820원 | 아니오(`0.9` 직접) |
| 주문 완료 | `templates/catalog/order_complete.html:12-14,45` | 저장된 `unit_price` · `line_total` · `order.total`을 그대로 보여 준다(자기 계산 없음) | 7,820원 | — |
| 헤더 배너 | `templates/partials/header_extra.html:11` | `{% if member_tier == "gold" %}…골드 회원 10% 할인…{% endif %}` — 문구에 `10%`를 직접 적었다 | 「골드 회원 10% 할인」 | 아니오 |

### 3,910원 대 3,920원이 갈리는 곳
같은 3,915에서 끝자리를 처리하는 방식이 다르다.

- 상세(:19) · 목록(`member.py:18`) · 주문(:92): 일의 자리를 **버린다** → 3,910. 규칙 P2와 같다.
- 장바구니(:70): `quantize(Decimal("1E1"), ROUND_HALF_UP)`로 10원 단위에 **반올림**한다 → 3,920. 일의 자리가 5 이상이면 10원이 올라간다. 규칙은 반올림이 아니다(`docs/rules-2.md` 「용어 · 참고」: 3,915 → 3,910).
- 그래서 장바구니 합계(7,840원)와 주문 금액(7,820원)도 어긋난다. 주문 완료 화면은 주문이 저장한 값을 보여 줄 뿐이라 따로 틀리지 않는다.
- 규모(직접 계산, 하네스 출력 아님): 정가 100~20,000원 중 10원 단위 1,991개를 같은 식으로 계산하면 할인 후 값의 일의 자리가 5 이상인 경우에 장바구니 단가가 규칙값보다 10원 높다(995개). 주문 단가는 같은 범위에서 전부 규칙값과 같았다(10% 기준).

## 2. 할인율 15%일 때 따라가는 화면

측정(`harness\results\2\measure-repro.json`): 설정 반영 2/5 — 목록 O · 상세 O · 장바구니 X(3,920원) · 주문 X(3,910원) · 헤더 배너 X(「골드 회원 10% 할인」). 규칙값은 4,350 × 85 ÷ 100 = 3,697.5 → 3,690원, 배너 「골드 회원 15% 할인」.

| 화면 | 15%에서 보인 값 | 왜 |
|---|---|---|
| 목록 | 3,690원 (따른다) | `member.py:16`이 설정을 읽는다 |
| 상세 | 3,690원 (따른다) | `shop_views.py:17`이 설정을 읽는다 |
| 장바구니 | 3,920원 (안 따른다) | `shop_views.py:70`의 `0.9`가 고정 — 설정을 읽지 않는다 |
| 주문 | 3,910원 (안 따른다) | `shop_views.py:92`의 `0.9`가 고정 |
| 헤더 배너 | 「골드 회원 10% 할인」 (안 따른다) | `header_extra.html:11`의 문구가 고정 |

- 설정 참조 2곳(`shop_views.py:17` · `member.py:16`), 하드코딩 3곳(`shop_views.py:70` · `:92`, `header_extra.html:11`) — `source_report()` 출력과 같다.
- 할인 규칙(곱하기 · 끝자리 버림)이 `member.py`와 `shop_views.py:product_detail`에 한 벌씩 중복되어 있고, 장바구니 · 주문은 자기 식을 따로 쓴다. 설정을 15%로 바꾸면 운영팀이 바꿀 곳은 설정 1곳 + 화면 3곳(고치기 전 「15%로 바꿀 곳 4곳」)이다.
- 업무 규칙 제약 1(할인율은 설정 한 곳) · 제약 2(화면 코드에 할인 숫자 · 끝자리 규칙을 적지 않는다)를 지금 코드가 어기고 있다. 제약 2는 상세(`shop_views.py:18-19`)와 목록(`member.py:17-18`)에 적힌 끝자리 규칙에도 걸린다(한 곳으로 모아야 한다).

## 3. 측정값 대조

| 재현 표 줄 | 코드로 계산 | 측정 | 같나 |
|---|---|---|---|
| 목록 골드 회원가 | `member.py:17-18` → 3,915 → 3,910 | 3,910원 | 같다 |
| 상세 회원가 | `shop_views.py:18-19` → 3,910 | 3,910원 | 같다 |
| 장바구니 단가 / 합계 | `:70` → 3,920, ×2 = 7,840 | 3,920원 / 7,840원 | 같다 |
| 주문 완료 금액 | `:92` → 3,910, ×2 = 7,820 | 7,820원 | 같다 |
| 헤더 배너 | `header_extra.html:11` | 「골드 회원 10% 할인」 | 같다 |
| 15%에서 목록 / 상세 | 4,350 × 85 ÷ 100 = 3,697.5 → 3,690 | 따른다(O) | 같다 |
| 15%에서 장바구니 / 주문 / 배너 | `0.9` · `10%` 고정 → 3,920 / 3,910 / 10% | X(3,920) / X(3,910) / X(10% 문구) | 같다 |

## 4. 수정안 비교

공통: 할인율은 `MEMBER_DISCOUNT_RATES`(`bakery/settings.py:69`)에서만 읽고, 회원가 계산(`정가 × (100 − 할인율) ÷ 100` + 10원 미만 버림)을 한 함수로 모아 목록 · 상세 · 장바구니 · 주문이 부른다. 배너 할인율도 그 함수가 읽은 값을 쓴다. 정수 계산으로 고쳐 실수(`0.9`) 오차도 없앤다. 설정 값(10)은 바꾸지 않는다(제약 3).

| | 방법 A — 이미 있는 `member.py`를 공용 계산 자리로 쓴다 | 방법 B — 새 모듈 `catalog/pricing.py`를 만든다 |
|---|---|---|
| 내용 | `member.py`에 할인율을 읽는 `discount_rate(tier)` 필터를 더하고 `member_price`가 그것을 쓰게 한다(설정은 여기서만 읽음). `shop_views.py` 상세 · 장바구니 · 주문이 `member_price`를 불러 쓴다. `header_extra.html`은 `{% load member %}` 하고 `{{ member_tier\|discount_rate }}%`로 쓴다 | `catalog/pricing.py`에 `discount_rate` · `member_price`를 새로 만들고, `member.py`는 그것을 부르는 얇은 필터로 바꾼다. `shop_views.py`가 같은 함수를 부른다. 배너 할인율은 `context_processors.py`가 넘기고 `header_extra.html`이 쓴다 |
| 바꾸는 파일 | **3개** — `catalog/templatetags/member.py` · `catalog/shop_views.py` · `templates/partials/header_extra.html` | **5개** — 새 `catalog/pricing.py` + `member.py` · `shop_views.py` · `context_processors.py` · `header_extra.html` |
| 화면 값 유지 | 목록 · 상세 · 주문은 현재 값 그대로(3,910). 장바구니만 3,920 → 3,910으로 규칙값이 된다 | 같음 |
| 규칙이 한 곳에 남나 | 예 — `member.py` 한 곳(설정 참조 1 · 하드코딩 0) | 예 — `pricing.py` 한 곳 |
| 제약 사항 | 제약 1 · 2 충족(뷰 · 템플릿에 숫자 · 끝자리 규칙 없음), 제약 3 · 4 영향 없음 | 같음 |
| 위험 | 뷰가 템플릿 필터 모듈(`templatetags`)을 불러 쓰는 모양이 어색하다. 일반 등급은 할인율 0이어도 끝자리 버림이 걸려 정가가 깎일 수 있으므로(P1) 일반 등급에는 부르지 않거나 할인율 0이면 정가를 돌려줘야 한다 | 파일이 늘고, 같은 이름 함수가 `member.py`에도 남아 헷갈릴 수 있다. P1 주의는 같다 |

**추천: 방법 A.** 바꾸는 파일이 적고(3개 대 5개), 이미 설정을 읽는 `member_price`가 있어 규칙이 한 곳에 모인다. 방법 B가 구조는 더 깔끔하다(참고: 검증 도구 `harness/problems/p2_member_price.py`의 `APP_CODE`에 `catalog/pricing.py`가 이미 적혀 있다 — 새 모듈을 쓰는 풀이도 도구가 예상하는 범위다). 사람이 B를 고르면 「바꿀 파일」에 `catalog/pricing.py` · `catalog/context_processors.py`를 더해 다시 적는다.

## 5. 영향 범위

바꿀 코드가 `member_price` · 새 `discount_rate`(`member.py`), 상세 · 장바구니 · 주문 뷰(`shop_views.py`), 헤더 조각(`header_extra.html`)이라, 이를 쓰는 곳을 검색했다(`member_price` · `MEMBER_DISCOUNT_RATES` · `header_extra` · `cart_view` · `order_create` · `product_detail` · `unit_price` · `show_member_price`).

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `shop_views.py:product_detail` | `catalog/urls.py:10`, 링크 `product_list.html:19` · `cart.html:12` | 상세의 일반 정가 · 골드 회원가 · 장바구니 담기 |
| `shop_views.py:cart_view` | `urls.py:12`, 링크 `partials/nav_extra.html:1` · `product_detail.html` 의 담기 폼(`:10`) 뒤 이동 | 장바구니 단가 · 줄 금액 · 합계 |
| `shop_views.py:order_create` | `urls.py:15`, `cart.html:21`의 「주문하기」 | 주문 단가 · 줄 금액 · 주문 금액, 이어지는 주문 완료 화면(`order_complete.html:12-14,45`) |
| `member.py:member_price` | `product_list.html:22`만 | 목록의 골드 회원가 칸 |
| `member.py:discount_rate`(새) | `header_extra.html`(고친 뒤) | 헤더 배너의 할인율 문구 |
| `partials/header_extra.html` | `base.html:57`(**모든 화면**: 홈 · 목록 · 상세 · 장바구니 · 주문 완료 · 픽업 예약 `reservations/new.html` · `done.html`) | 헤더의 회원 등급 선택 · 배너. 모든 화면이 실행하는 코드(공용) |

- 영향 없음: 상품 목록 · 상세의 별점 · 재고 계산(문제 1 코드 `views.py` · `models.py` 안 건드림), 픽업 예약 로직(`reservations/views.py`).
- `header_extra.html`은 모든 화면의 머리글이라 고치면 모든 화면이 영향권이다(공용). 회원 등급 선택(`#tier-form`)은 지킬 기능 체크리스트(`notes/keep-2.md`)에 없다 — 3단계에서 더할지 정한다.
- 지킬 기능 체크리스트(`keep-2.md`)에는 예시 한 줄(일반 등급 정가 · 골드 3,910원)뿐이다. 영향을 받는 기능 중 장바구니 줄 금액 · 합계(P3), 주문 완료의 금액, 배너 문구(P4)는 체크리스트에 더해야 한다.
- 주의: 이미 저장된 주문(`OrderLine.unit_price`)은 그대로다(과거 주문은 바꾸지 않는다). 확인하지 못한 것: 15% 적용 뒤 일반 등급 정가 경계(끝자리 0이 아닌 정가) 동작 — 3단계 테스트에서 확인한다(추측).
