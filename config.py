"""애플리케이션 설정.

보안 참고:
- SECRET_KEY는 소스코드에 하드코딩하지 않고 환경변수에서 읽는다. (베이스 코드의 'secret!' 하드코딩 제거)
- 환경변수가 없으면 실행 시 무작위 키를 생성한다. (재시작 시 세션 무효화되지만, 키 노출보다 안전)
"""
import os
import secrets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
DATABASE = os.path.join(BASE_DIR, "market.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")

# 업로드 정책 (NFR-1-9)
MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2MB
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

# 플랫폼 정책 상수
REPORT_THRESHOLD_PRODUCT = 3   # 이 횟수 이상 신고된 상품은 자동 차단
REPORT_THRESHOLD_USER = 3      # 이 횟수 이상 신고된 유저는 휴면 전환
INITIAL_BALANCE = 10000        # 가입 시 초기 잔액(포인트)

# 로그인 무차별 대입 방어 (NFR-1-11)
LOGIN_MAX_ATTEMPTS = 5         # 허용 실패 횟수
LOGIN_LOCK_SECONDS = 300       # 잠금 시간(초)

# 세션 쿠키 보안 (NFR-1-5)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
