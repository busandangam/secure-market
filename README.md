# Tiny Second-hand Shopping Platform (Secure Coding)

시큐어 코딩 원칙을 적용한 중고거래 웹 플랫폼입니다.
Flask + Flask-SocketIO + SQLite 기반이며, 회원가입/상품/실시간 채팅/신고·자동제재/송금/검색/관리자 기능을 제공합니다.

## 환경 설정

miniconda(또는 anaconda)가 필요합니다. https://docs.anaconda.com/free/miniconda/index.html

```bash
git clone https://github.com/busandangam/secure-market.git
cd secure-market
conda env create -f enviroments.yaml
conda activate secure_coding
```

## 실행 방법

```bash
# (권장) 비밀값을 환경변수로 지정
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
export ADMIN_PASSWORD='원하는_관리자_비밀번호'

python app.py
```

- 서버: http://localhost:5000
- 최초 실행 시 관리자 계정(`admin`)이 생성됩니다.
  - `ADMIN_PASSWORD` 환경변수를 지정하면 해당 값 사용
  - 지정하지 않으면 무작위 비밀번호가 생성되어 **콘솔에 1회 출력**됩니다.
- 외부 접속 테스트가 필요하면 ngrok 사용:
  ```bash
  sudo snap install ngrok
  ngrok http 5000
  ```

## 주요 기능

| 기능 | 설명 |
|---|---|
| 회원 | 가입(아이디 중복 방지), 로그인(실패 5회 잠금), 마이페이지(소개글·비밀번호 변경) |
| 상품 | 등록(사진 업로드)·조회·상세·수정·삭제, 내 상품 관리 |
| 검색 | 상품명 부분 일치 검색 (차단 상품 제외) |
| 채팅 | 전체 실시간 채팅, 1:1 채팅(대화 저장) |
| 신고 | 사유 필수, 중복 신고 차단, 3회 누적 시 상품 차단 / 유저 휴면 자동 전환 |
| 송금 | 포인트 기반 송금(원자적 트랜잭션), 송금 내역 조회 |
| 관리자 | 사용자(휴면 처리/해제)·상품(차단/삭제)·신고(승인/기각) 관리 |

## 적용된 보안 조치 (요약)

- 비밀번호 bcrypt 해시 저장, 로그인 실패 메시지 통일, 실패 횟수 제한
- 모든 DB 질의 파라미터 바인딩 (SQL Injection 방지), 검색어 LIKE 이스케이프
- Jinja2 autoescape 유지 + 채팅 textContent 렌더링 (XSS 방지)
- 전역 CSRF 보호 (모든 POST에 토큰)
- 서버 측 인증/인가: login_required / admin_required / 소유자 검증 (IDOR 방지)
- SECRET_KEY·관리자 비밀번호 하드코딩 제거 (환경변수)
- 서버 측 입력값 검증 (길이·형식·범위, 가격·금액 정수 강제)
- 업로드 파일 확장자 화이트리스트 + UUID 파일명 + 2MB 제한
- 세션 쿠키 HttpOnly/SameSite, 로그인 시 세션 재발급 (세션 고정 방지)
- debug 기본 off, 커스텀 에러 페이지 (내부 정보 미노출)
- 송금: BEGIN IMMEDIATE 트랜잭션 + 조건부 UPDATE (경합·잔액 변조 방지)

## 테스트

```bash
python smoke_test.py   # 기능 + 보안 통제 31건 자동 검증
```
