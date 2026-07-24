"""서버 측 입력값 검증 계층 (NFR-1-8).

모든 사용자 입력은 이 모듈의 함수를 거쳐 형식/길이/범위를 검증한다.
클라이언트 측 검증(HTML required 등)은 사용성 보조일 뿐, 신뢰하지 않는다.
"""
import re

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")

# 각 필드 (최소, 최대) 길이
LIMITS = {
    "bio": (0, 500),
    "title": (1, 100),
    "description": (1, 2000),
    "reason": (1, 500),
    "message": (1, 1000),
    "search": (0, 100),
}


def validate_username(value: str):
    """계정명: 3~20자 영숫자/밑줄만 허용."""
    value = (value or "").strip()
    if not USERNAME_RE.fullmatch(value):
        return None, "계정명은 3~20자의 영문/숫자/밑줄(_)만 사용할 수 있습니다."
    return value, None


def validate_password(value: str):
    """비밀번호: 8~72자 (bcrypt 입력 한계 72바이트 고려)."""
    value = value or ""
    if len(value) < 8 or len(value.encode("utf-8")) > 72:
        return None, "비밀번호는 8자 이상 72자 이하여야 합니다."
    return value, None


def validate_text(field: str, value: str):
    """일반 텍스트 필드 길이 검증."""
    lo, hi = LIMITS[field]
    value = (value or "").strip()
    if not (lo <= len(value) <= hi):
        return None, f"입력 길이가 올바르지 않습니다. ({lo}~{hi}자)"
    return value, None


def parse_positive_int(value: str, *, allow_zero: bool = False, max_value: int = 10**9):
    """가격/금액: 정수만 허용, 범위 검증. (음수·소수·문자열 거부)"""
    value = (value or "").strip()
    if not value.isdigit():  # isdigit은 '-'와 '.'을 거부한다
        return None, "숫자만 입력할 수 있습니다."
    n = int(value)
    if n == 0 and not allow_zero:
        return None, "0보다 큰 값을 입력하세요."
    if n > max_value:
        return None, "허용 범위를 초과했습니다."
    return n, None


def escape_like(value: str) -> str:
    r"""LIKE 패턴 메타문자(%, _) 이스케이프. 검색어가 와일드카드로 해석되는 것을 방지."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
