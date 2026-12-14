# 문제 2 코드 리뷰 (review-diff, 기준 baseline-2)

**결론: 필수 수정 0건 · 참고 3건.**

## 확인 결과

| 확인 | 결과 | 근거 |
|---|---|---|
| 바뀐 앱 파일 ↔ 「바꿀 파일」 | 통과 | `catalog/shop_views.py` · `catalog/templatetags/member.py` · `templates/partials/header_extra.html` 3개뿐, 모두 「바꿀 파일」 안 |
| 테스트 · 제공 도구 · `harness/` · seed · `diagnostics.py` · `docs/` · `bakery/settings.py` | 통과 | `git diff baseline-2 --stat`에 없음(바뀐 것은 위 3개 + `notes/FEATURE_MAP.md`) |
| 커밋 · 태그 · 수정 허용 설정 | 통과 | HEAD는 `f5a714b`(베이스라인), 새 태그 없음, 수정 허용은 남아 있지 않음 |
| 기능 유지 | 통과 | `[회귀 테스트] 5개 중 5개 통과`, `[영향 범위] … 테스트가 없는 기능 0개` |
| 제약 1~4 | 통과 | 설정 참조 `member.py` 1곳, 뷰 · 템플릿의 `0.9` · `10%` · 반올림 제거, `settings.py` 그대로, 금액 형식 그대로 |
| 완료 조건: 모든 화면 금액이 P1~P4대로 같다 | 통과 | C1 통과, 장바구니도 `member_price`를 써 목록 · 상세 · 주문과 같은 식 |
| 완료 조건: 설정 한 곳만 바꾸면 다섯 화면이 따라간다 | 통과 | G1 5/5, G2 설정 참조 1곳 · 하드코딩 0곳 |

## 지적

| 구분 | 파일:줄 | 내용 | 고칠 방법 |
|---|---|---|---|
| 참고 | `catalog/templatetags/member.py:18-20` | `discount_rate`가 설정을 직접 인덱싱해, 설정에 없는 등급이면 `KeyError`. 지금은 `set_tier`가 `basic` · `gold`만 넣어 닿지 않고, 고치기 전 코드도 같았다 | 등급이 늘 때 `.get(tier, 0)` 검토. 지금은 불필요 |
| 참고 | `catalog/shop_views.py:4` | 뷰가 `templatetags.member`에서 함수를 import한다(방법 A의 결과) | 나중에 계산 함수를 별도 모듈로 옮길 때 정리. 이번 범위 밖 |
| 참고 | `notes/FEATURE_MAP.md` | 「(새로 둔다)」 문구만 지움. `notes/`는 쓰기 허용 | 조치 없음 |

## 이 리뷰가 직접 확인하지 못한 것

- 리뷰 시점에는 `--label after`의 `[범위]` · 측정 비교, `check.py all`을 돌리지 않았다(아래 실측 참고).
- 브라우저에서 화면을 직접 열어 보지 못했다(렌더링은 P4 · S1 테스트 통과로만 확인).

## 실측 (`check.py 2 --label after`, before 대비)

| 지표 | 전 | 후 |
|---|---|---|
| 장바구니 단가 | 3,920원 | 3,910원 |
| 상세 회원가 | 3,910원 | 3,910원 |
| 설정 반영 화면 | 2/5 | 5/5 |
| 설정 참조 | 2곳 | 1곳 |
| 하드코딩 | 3곳 | 0곳 |
| 15%로 바꿀 곳 | 4곳 | 1곳 |

`[범위] 통과 — baseline-2 뒤 바꿀 파일 3개 중 3개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로`
