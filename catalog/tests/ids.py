"""ID 검사 도구: `notes/FEATURE_MAP.md`(매핑)와 테스트 파일 주석의 ID가 규칙대로고 서로 맞는지 본다.

ID 규칙은 CLAUDE.md 「이름 규칙」의 「기능 · 테스트 ID」를 따른다. 이 파일은 규칙을 읽는 코드일 뿐이다.
    기능 ID  F-{DOMAIN}-{NNN}              테스트 ID  T-{DOMAIN}-{NNN}-{TYPE}-{NNN}
    테스트 주석  # 기능: <기능 이름> (<번호>) · F-… · T-…   (테스트 함수 바로 위 줄)

쓰는 곳: catalog/tests/test_2_ids.py · reservations/tests/test_3_ids.py
각 check_* 함수는 어긋난 곳을 설명하는 문장 목록을 돌려준다(비어 있으면 어긋남 없음).
"""

import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
MAP_PATH = APP / "notes" / "FEATURE_MAP.md"

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")
FEATURE_ID = re.compile(rf"^F-({'|'.join(DOMAINS)})-(\d{{3}})$")
TEST_ID = re.compile(rf"^T-({'|'.join(DOMAINS)})-(\d{{3}})-({'|'.join(TYPES)})-(\d{{3}})$")
PROBLEM_CELL = re.compile(r"문제\s*(\d+)")
COMMENT_IDS = re.compile(r"·\s*(F-\S+)\s*·\s*(T-\S+)\s*$")
TEST_DEF = re.compile(r"^\s*def (test_\w+)\(")


def parse_map(path=MAP_PATH):
    """매핑 표를 읽어 행 목록을 돌려준다. 테스트 칸이 빈 행(테스트 전 기능)은 건너뛴다.

    행: {"line": 줄 번호, "feature": 기능 ID, "code": 코드 칸 글, "problem": 문제 번호 또는 None,
         "tests": [(테스트 ID, 테스트 이름 또는 "")]}
    """
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 5 or cells[0] == "기능 ID" or set(cells[0]) <= set("-: "):
            continue
        feature, _name, code, test_cell, standard = cells[:5]
        if not test_cell:
            continue
        tests = []
        for part in test_cell.split("<br>"):
            test_id, _, name = part.partition("→")
            if test_id.strip():
                tests.append((test_id.strip(), name.strip()))
        found = PROBLEM_CELL.search(standard)
        rows.append({"line": number, "feature": feature, "code": code,
                     "problem": int(found.group(1)) if found else None, "tests": tests})
    return rows


def check_format(rows):
    """기능 ID · 테스트 ID가 형식에 맞고, 테스트 ID의 DOMAIN · 앞 NNN이 소속 기능과 같은가."""
    problems = []
    for row in rows:
        where = f"FEATURE_MAP.md {row['line']}줄"
        feature = FEATURE_ID.match(row["feature"])
        if not feature:
            problems.append(f"{where}: 기능 ID 「{row['feature']}」가 F-{{DOMAIN}}-{{NNN}} 형식이 아니다 (DOMAIN: {', '.join(DOMAINS)})")
        if row["problem"] is None:
            problems.append(f"{where}: 검증 기준 번호 칸에 「문제 N · 번호」가 없다")
        for test_id, name in row["tests"]:
            test = TEST_ID.match(test_id)
            if not test:
                problems.append(f"{where}: 테스트 ID 「{test_id}」가 T-{{DOMAIN}}-{{NNN}}-{{TYPE}}-{{NNN}} 형식이 아니다 (TYPE: {', '.join(TYPES)})")
            elif feature and test.group(1, 2) != feature.group(1, 2):
                problems.append(f"{where}: 테스트 ID 「{test_id}」의 DOMAIN · 번호가 기능 ID 「{row['feature']}」와 다르다")
            if not name:
                problems.append(f"{where}: 테스트 ID 「{test_id}」에 이름(→ 뒤)이 없다")
    return problems


def check_duplicates(rows):
    """기능 ID · 테스트 ID가 매핑 안에서 한 번씩만 나오는가(저장소 전체 매핑 기준)."""
    problems = []
    seen_features, seen_tests = {}, {}
    for row in rows:
        if row["feature"] in seen_features:
            problems.append(f"기능 ID 「{row['feature']}」가 FEATURE_MAP.md {seen_features[row['feature']]}줄과 {row['line']}줄에 겹친다")
        seen_features.setdefault(row["feature"], row["line"])
        for test_id, _ in row["tests"]:
            if test_id in seen_tests:
                problems.append(f"테스트 ID 「{test_id}」가 FEATURE_MAP.md {seen_tests[test_id]}줄과 {row['line']}줄에 겹친다")
            seen_tests.setdefault(test_id, row["line"])
    return problems


def read_comments(problem):
    """test_<N>_*.py에서 테스트 함수 바로 위 주석의 ID를 읽는다. 돌려주는 값: [(파일 이름, 줄 번호, 함수 이름, 기능 ID, 테스트 ID)]

    ID가 적힌 주석만 읽는다. 문제 1처럼 주석에 ID가 없는 테스트는 목록에 나오지 않는다.
    """
    found = []
    for file in sorted(APP.glob(f"*/tests/test_{problem}_*.py")):
        if file.stem.endswith("_ids"):
            continue  # 이 검사 자신은 대상이 아니다
        lines = file.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            defined = TEST_DEF.match(line)
            if not defined or index == 0:
                continue
            previous = lines[index - 1].strip()
            ids = COMMENT_IDS.search(previous) if previous.startswith("#") else None
            if ids:
                found.append((file.name, index + 1, defined.group(1), ids.group(1), ids.group(2)))
    return found


def check_comments(problem, rows):
    """문제 N의 매핑 행과 테스트 주석이 서로 맞는가. 매핑에만 있거나 주석에만 있거나 짝이 다르면 알린다."""
    mine = [row for row in rows if row["problem"] == problem]
    mapped = {test_id: (name, row["feature"]) for row in mine for test_id, name in row["tests"]}
    commented = {}
    problems = []
    for file, line, function, feature, test_id in read_comments(problem):
        where = f"{file}:{line}"
        if test_id in commented:
            problems.append(f"{where}: 테스트 ID 「{test_id}」가 {commented[test_id]}에도 있다")
        commented.setdefault(test_id, where)
        if test_id not in mapped:
            problems.append(f"{where}: 주석의 테스트 ID 「{test_id}」가 FEATURE_MAP.md에 없다")
            continue
        name, mapped_feature = mapped[test_id]
        if name != function:
            problems.append(f"{where}: 「{test_id}」의 함수 이름이 {function}인데 FEATURE_MAP.md에는 {name}이다")
        if mapped_feature != feature:
            problems.append(f"{where}: 주석의 기능 ID 「{feature}」가 FEATURE_MAP.md의 「{mapped_feature}」와 다르다")
    for test_id, (name, _feature) in mapped.items():
        if test_id not in commented:
            problems.append(f"FEATURE_MAP.md의 「{test_id}」({name})에 해당하는 테스트 주석이 test_{problem}_*.py에 없다")
    return problems
