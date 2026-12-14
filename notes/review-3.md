# 문제 3 코드 리뷰 — baseline-3 대비 `reservations/views.py`

**결론: 필수 수정 0건, 참고 2건.** 바뀐 파일은 `reservations/views.py` 하나(+6 −2)다.

## 확인 결과

| 확인 | 결과 | 근거 |
|---|---|---|
| 앱 파일 변경이 「바꿀 파일」 안에만 있나 | 통과 | `git diff baseline-3 --stat`에 `reservations/views.py` 1개만 나온다 |
| 새 파일이 있나 | 통과 | `git status --short`에 ` M reservations/views.py` 한 줄뿐 |
| 테스트 · 제공 테스트 도구 · `harness/` · seed · `bakery/diagnostics.py` · `docs/` · `notes/`가 그대로인가 | 통과 | `git diff baseline-3 --stat -- notes docs harness`가 비어 있다 |
| 요청 없는 커밋 · 태그, 남은 수정 허용 설정이 없나 | 통과 | HEAD(`cc13a4d`)의 태그는 `baseline-3`뿐. `.claude/settings.local.json`에는 `manage.py test*` 허용만 남았다 |
| 기능 유지 | 통과 | `[회귀 테스트] 7개 중 7개 통과` |
| 「영향 범위」 표의 기능별 테스트 | 통과 | `[영향 범위] … 영향을 받는 기능 9개 · 그중 테스트가 없는 기능 0개` |
| 제약 사항(우선순위 · 안내 문구 · 저장과 알림) | 통과 | diff는 휴무 비교 한 줄과 한도 합계 쿼리뿐. `elif` 순서(RP5 → RP4 → RP1 → RP2 → RP3 → RP6) · 문구 · 저장 · 알림 코드는 그대로 |
| 완료 조건: 휴무 요일(RP1) | 통과 | `views.py:51`이 `pickup_date.weekday()`(월 = 0)와 `closed_weekday`를 비교한다. `[재현 테스트] … (C1 · 테스트 4개)` 통과 |
| 완료 조건: 하루 한도(RP6) | 통과 | `views.py:65-72`가 서울 시각 그날 0시 이상 ~ 다음 날 0시 미만으로 합계를 낸다. `[재현 테스트] … (C2 · 테스트 6개)` 통과 |
| 완료 조건: 나머지 규칙 · 문구 · 우선순위 · 저장 · 알림 | 통과 | 회귀 7개와 `test_3_ids.py` 3개 중 3개 통과 |

## 지적

| 구분 | 파일:줄 | 내용 | 고칠 방법 |
|---|---|---|---|
| 필수 수정 | 없음 | | |
| 참고 | `reservations/views.py:65-66` | `make_aware(combine(…, time.min))`는 서울에 일광절약시간이 없어 지금은 안전하다. 시간대를 바꾸면 자정에 모호하거나 없는 시각이 생길 수 있다. 이번 요청의 범위 밖이다. | 조치 필요 없음 |
| 참고 | `reservations/views.py:50-51` | 날짜 범위(RP4) 판단이 휴무 판단보다 앞에 있는 순서는 baseline과 같다. 우선순위(PRIO)가 그대로임을 확인한 것이다. | 조치 필요 없음 |

## 이 리뷰가 직접 확인하지 못한 것

- 리뷰는 `check.py 3 --label after`를 돌리지 못한다(결과 파일을 쓰므로). `[범위]`는 수정 담당이 돌린 출력으로 확인했다: `[범위] 통과 — baseline-3 뒤 바꿀 파일 1개 중 1개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로`
- 브라우저 화면에서 `docs/request-3.md`의 「화면에서 직접 보기」 세 경우를 해 보지 못했다. 재현 테스트가 같은 입력을 검사하지만 화면 확인은 「직접 확인 필요」다.
- `git status`의 LF → CRLF 경고는 내용 변경이 아닌 줄바꿈 경고로 보인다(추측).
