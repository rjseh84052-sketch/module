# 문제 1 원인 분석 — 상품 목록이 느린 이유

코드는 고치지 않았다. 근거는 직접 열어 본 코드와 `harness\measure.py 1 --label repro`의 측정값이다.

## 1. 요청 주소 → 뷰 → 템플릿 → 모델

| 단계 | 위치 | 하는 일 | 쿼리 |
|---|---|---|---|
| 주소 | `catalog/urls.py:9` | `products/` → `views.product_list` | |
| 뷰 | `catalog/views.py:29` | 판매 중 상품을 종류 순서 · 이름순으로 가져오는 쿼리셋을 만든다(아직 실행 전). `select_related` · `prefetch_related`가 없다 | |
| 뷰 | `catalog/views.py:32-34` | `?category=`가 있으면 종류를 조회하고(`get_object_or_404`) 상품을 그 종류로 줄인다 | 종류 있을 때만 +1 |
| 뷰 | `catalog/views.py:37`, `9-13` | `category_nav()` — 종류별 판매 중 상품 수를 한 번에 센다 | 1 |
| 템플릿 | `templates/catalog/product_list.html:5` | `products\|length`가 쿼리셋을 처음 실행해 상품을 가져온다. 결과는 쿼리셋에 저장되어 `:17`의 반복이 다시 묻지 않는다 | 1 |
| 템플릿 | `product_list.html:20` | `product.category.name` — 종류를 미리 가져오지 않아 상품마다 조회 | 상품당 1 |
| 템플릿 → 모델 | `product_list.html:23` → `models.py:54` | `ingredient_names`가 `self.ingredients.order_by("name")`을 실행(R3) | 상품당 1 |
| 템플릿 → 모델 | `product_list.html:24` → `models.py:62` | `stock_total`이 `self.stocks.filter(store__is_open=True).aggregate(...)`을 실행(R4) | 상품당 1 |
| 템플릿 → 모델 | `product_list.html:27` ×2 → `models.py:68` | `rating_summary`를 **두 번** 부른다(`{% if %}` 조건과 표시). 부를 때마다 `self.reviews.filter(...).aggregate(...)` 실행(R5) | 상품당 2 |

## 2. 쿼리 수가 나오는 계산

상품 1개당 1 + 1 + 1 + 2 = **5쿼리**, 상품 수와 무관한 쿼리가 2개(상품 목록 1 · 종류 필터 숫자 1), 종류를 고르면 1개 더(종류 조회).

| 화면 | 상품 수 | 계산 | 측정 |
|---|---|---|---|
| 케이크 | 20 | 5 × 20 + 2 + 1(종류 조회) = 103 | 103 |
| 식빵·하드빵 | 120 | 5 × 120 + 2 + 1 = 603 | 603 |
| 전체 | 600 | 5 × 600 + 2 = 3,002 | 3,002 |

세 값 모두 계산과 정확히 같다. 원인은 상품마다 관련 데이터(종류 · 재료 · 재고 · 리뷰)를 따로 묻는 N+1 패턴이고, 시간(78 → 400 → 2,050ms)도 같은 비율로 늘어난다.

## 3. 수정 방법 비교

| | 방법 A — 한꺼번에 미리 가져오기 + 모델 속성이 그것을 쓴다 | 방법 B — 뷰에서 DB 집계로 계산해 템플릿이 그 값을 쓴다 |
|---|---|---|
| 내용 | `views.py`: `select_related("category")` + `Prefetch`로 재료 · 영업 매장 재고 · 숨김 아닌 리뷰를 상품 전체에 대해 한 번씩. `models.py`: 세 속성이 미리 가져온 값이 있으면 그것으로 계산하고 없으면 지금처럼 묻는다. 템플릿은 그대로 | `views.py`: 재고 합 · 리뷰 합과 개수를 `annotate`(서브쿼리)로 계산. `product_list.html`: 속성 대신 계산된 값을 쓰도록 바꾼다 |
| 바꾸는 파일 | 2개(`views.py` · `models.py`) | 2개 이상(`views.py` · `product_list.html`, 재료 R3는 어차피 미리 가져와 가공해야 해서 `models.py`나 템플릿에 R3 · R5 서식 규칙이 한 벌 더 생긴다) |
| 쿼리 수(예상) | 상품 수와 무관하게 6개(종류 선택 시 7개) | 비슷하게 상수 |
| 값 유지 | R3 · R4 · R5의 계산 코드가 `models.py` 한 곳에 남는다. 상품 상세의 별점(`rating_summary`)도 같은 코드를 쓴다 | 규칙(반올림 · 「외 N개」 · 품절)이 뷰와 템플릿으로 갈라져 목록과 상세가 어긋날 위험 |
| 위험 | 미리 가져온 값과 없을 때의 경로가 둘이라, 둘 다 같은 값이어야 한다 | 서브쿼리 두 개를 한 쿼리에 합칠 때 합계가 중복되기 쉽다 |
| 제약 | 페이지 나누기 · 캐시 없음(제약 1 · 2 지킴), 요청마다 새로 가져오므로 R7 지킴 | 같음 |

**추천: 방법 A.** 파일이 적고(2개, 템플릿은 그대로), 규칙 계산을 `models.py` 한 곳에 두어 화면 값이 바뀔 여지가 작다.

주의할 점: 재료는 DB가 이름으로 정렬하던 것을 미리 가져온 뒤 Python이 이름순으로 정렬하게 된다. 한글 음절은 코드 값 순서가 가나다순이라 같은 순서가 나온다(코드 근거가 아니라 문자 인코딩 특성 — 테스트로 확인한다).

## 4. 영향 범위

바꿀 코드가 `Product`의 세 속성과 목록 뷰라서, 이를 쓰는 곳을 검색했다(`ingredient_names` · `stock_total` · `rating_summary` · `product_list`).

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `views.py:product_list` | `urls.py:9`, 링크 `base.html:54` · `home.html:11,13` · `order_complete.html:20` · `product_detail.html:5` | 상품 목록 화면(전체 · 종류별) |
| `models.py:Product.ingredient_names` | `product_list.html:23`만 | 목록의 주요 재료(R3) |
| `models.py:Product.stock_total` | `product_list.html:24`만(상세 재고는 `shop_views.py:25`가 따로 계산) | 목록의 재고 · 품절(R4) |
| `models.py:Product.rating_summary` | `product_list.html:27` **과** `product_detail.html:21` | 목록의 별점(R5) **과 상품 상세의 별점** |

- 상품 상세의 별점은 목록 밖의 화면인데 같은 속성을 쓰므로 함께 영향을 받는다. 미리 가져온 값이 없을 때 지금처럼 묻는 경로가 이 화면을 지킨다.
- 상세의 별점 기능은 `notes/keep-1.md`에 없다. 테스트로 지켜야 한다.
- 영향 없음: 홈 · 장바구니 · 주문 · 픽업 예약(`reservations/views.py`는 `Product`를 가져오지만 세 속성을 쓰지 않는다).
