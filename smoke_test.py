"""스모크 테스트: 핵심 기능 및 보안 통제 검증 (4단계 체크리스트의 자동화 부분)."""
import os
import re
import sys

os.environ["ADMIN_PASSWORD"] = "AdminTest123!"
if os.path.exists("market.db"):
    os.remove("market.db")

import app as appmod  # noqa: E402

app = appmod.app
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not cond else ""))


def get_csrf(client, path):
    html = client.get(path).get_data(as_text=True)
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else None


c1 = app.test_client()  # 사용자 alice
c2 = app.test_client()  # 사용자 bob
ca = app.test_client()  # 관리자

# ---------- 1. CSRF 보호 ----------
r = c1.post("/register", data={"username": "alice", "password": "password123", "password2": "password123"})
check("CSRF: 토큰 없는 POST 거부(400)", r.status_code == 400)

# ---------- 2. 회원가입 / 입력값 검증 ----------
tok = get_csrf(c1, "/register")
r = c1.post("/register", data={"csrf_token": tok, "username": "alice", "password": "password123", "password2": "password123"})
check("회원가입 성공(리다이렉트)", r.status_code == 302)

tok = get_csrf(c1, "/register")
r = c1.post("/register", data={"csrf_token": tok, "username": "alice", "password": "password123", "password2": "password123"})
check("아이디 중복 거부", r.status_code == 400)

tok = get_csrf(c1, "/register")
r = c1.post("/register", data={"csrf_token": tok, "username": "x", "password": "password123", "password2": "password123"})
check("잘못된 계정명 거부(2자)", r.status_code == 400)

tok = get_csrf(c1, "/register")
r = c1.post("/register", data={"csrf_token": tok, "username": "eve01", "password": "short", "password2": "short"})
check("짧은 비밀번호 거부", r.status_code == 400)

tok = get_csrf(c2, "/register")
c2.post("/register", data={"csrf_token": tok, "username": "bob", "password": "password123", "password2": "password123"})

# ---------- 3. 비밀번호 해시 저장 확인 ----------
import sqlite3
db = sqlite3.connect("market.db")
pw = db.execute("SELECT password FROM user WHERE username='alice'").fetchone()[0]
check("비밀번호 bcrypt 해시 저장(평문 아님)", pw.startswith("$2") and "password123" not in pw)

# ---------- 4. 로그인 / 인증 ----------
r = c1.get("/dashboard")
check("미로그인 시 대시보드 접근 차단(리다이렉트)", r.status_code == 302)

tok = get_csrf(c1, "/login")
r = c1.post("/login", data={"csrf_token": tok, "username": "alice", "password": "wrongpass!"})
check("잘못된 비밀번호 로그인 거부(401)", r.status_code == 401)

tok = get_csrf(c1, "/login")
r = c1.post("/login", data={"csrf_token": tok, "username": "alice", "password": "password123"})
check("로그인 성공", r.status_code == 302)
check("로그인 후 대시보드 접근", c1.get("/dashboard").status_code == 200)

tok = get_csrf(c2, "/login")
c2.post("/login", data={"csrf_token": tok, "username": "bob", "password": "password123"})

# 무차별 대입 잠금
cb = app.test_client()
for _ in range(5):
    tok = get_csrf(cb, "/login")
    cb.post("/login", data={"csrf_token": tok, "username": "victim", "password": "guess1234"})
tok = get_csrf(cb, "/login")
r = cb.post("/login", data={"csrf_token": tok, "username": "victim", "password": "guess1234"})
check("로그인 5회 실패 후 잠금(429)", r.status_code == 429)

# ---------- 5. 상품 CRUD / IDOR ----------
tok = get_csrf(c1, "/product/new")
r = c1.post("/product/new", data={"csrf_token": tok, "title": "자전거", "description": "타던 자전거 팝니다", "price": "5000"})
check("상품 등록", r.status_code == 302)

pid = db.execute("SELECT id FROM product WHERE title='자전거'").fetchone()[0]

tok = get_csrf(c1, "/product/new")
r = c1.post("/product/new", data={"csrf_token": tok, "title": "불량가격", "description": "x", "price": "-100"})
check("음수 가격 거부", r.status_code == 400)

tok = get_csrf(c1, "/product/new")
r = c1.post("/product/new", data={"csrf_token": tok, "title": "불량가격2", "description": "x", "price": "abc"})
check("문자열 가격 거부", r.status_code == 400)

# bob이 alice의 상품 수정 시도 (IDOR)
tok = get_csrf(c2, "/dashboard")
r = c2.post(f"/product/{pid}/edit", data={"csrf_token": tok, "title": "해킹", "description": "x", "price": "1"})
check("IDOR: 타인 상품 수정 차단(403)", r.status_code == 403)
r = c2.post(f"/product/{pid}/delete", data={"csrf_token": tok})
check("IDOR: 타인 상품 삭제 차단(403)", r.status_code == 403)

# ---------- 6. 검색 ----------
r = c1.get("/dashboard?q=자전거")
check("검색: 일치 상품 노출", "자전거" in r.get_data(as_text=True))
r = c1.get("/dashboard?q=%")
check("검색: LIKE 메타문자(%)가 전체를 반환하지 않음", "자전거" not in r.get_data(as_text=True))

# ---------- 7. XSS: 저장된 스크립트가 이스케이프되는지 ----------
tok = get_csrf(c1, "/product/new")
c1.post("/product/new", data={"csrf_token": tok, "title": "<script>alert(1)</script>", "description": "xss test", "price": "10"})
r = c1.get("/dashboard")
html = r.get_data(as_text=True)
check("XSS: 상품명 스크립트 이스케이프", "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html)

# ---------- 8. 송금 ----------
tok = get_csrf(c1, "/transfer")
r = c1.post("/transfer", data={"csrf_token": tok, "receiver": "bob", "amount": "3000"})
a = db.execute("SELECT balance FROM user WHERE username='alice'").fetchone()[0]
b = db.execute("SELECT balance FROM user WHERE username='bob'").fetchone()[0]
check("송금 성공 및 잔액 반영", a == 7000 and b == 13000, f"alice={a}, bob={b}")

tok = get_csrf(c1, "/transfer")
c1.post("/transfer", data={"csrf_token": tok, "receiver": "bob", "amount": "999999"})
a2 = db.execute("SELECT balance FROM user WHERE username='alice'").fetchone()[0]
check("잔액 초과 송금 거부(잔액 불변)", a2 == 7000, f"alice={a2}")

tok = get_csrf(c1, "/transfer")
c1.post("/transfer", data={"csrf_token": tok, "receiver": "alice", "amount": "100"})
a3 = db.execute("SELECT balance FROM user WHERE username='alice'").fetchone()[0]
check("자기 자신 송금 거부", a3 == 7000)

tok = get_csrf(c1, "/transfer")
c1.post("/transfer", data={"csrf_token": tok, "receiver": "bob", "amount": "-500"})
a4 = db.execute("SELECT balance FROM user WHERE username='alice'").fetchone()[0]
check("음수 금액 송금 거부", a4 == 7000)

# ---------- 9. 신고 → 자동 제재 ----------
# 상품 신고 3회 (alice, bob, 관리자 대신 제3 유저)
c3 = app.test_client()
tok = get_csrf(c3, "/register")
c3.post("/register", data={"csrf_token": tok, "username": "carol", "password": "password123", "password2": "password123"})
tok = get_csrf(c3, "/login")
c3.post("/login", data={"csrf_token": tok, "username": "carol", "password": "password123"})

for cx in (c1, c2, c3):
    tok = get_csrf(cx, "/report")
    cx.post("/report", data={"csrf_token": tok, "target_type": "product", "target_id": pid, "reason": "불량 상품"})
status = db.execute("SELECT status FROM product WHERE id=?", (pid,)).fetchone()[0]
check("신고 3회 누적 시 상품 자동 차단", status == "blocked", f"status={status}")

# 차단 상품 일반 유저 비노출
r = c2.get(f"/product/{pid}")
check("차단 상품 상세 접근 차단(404)", r.status_code == 404)

# 중복 신고 거부
tok = get_csrf(c1, "/report")
c1.post("/report", data={"csrf_token": tok, "target_type": "product", "target_id": pid, "reason": "또 신고"})
cnt = db.execute("SELECT COUNT(*) FROM report WHERE reporter_id=(SELECT id FROM user WHERE username='alice') AND target_id=?", (pid,)).fetchone()[0]
check("중복 신고 차단(1건 유지)", cnt == 1, f"count={cnt}")

# ---------- 10. 관리자 접근 통제 ----------
r = c1.get("/admin/")
check("일반 유저 관리자 페이지 차단(403)", r.status_code == 403)

tok = get_csrf(ca, "/login")
ca.post("/login", data={"csrf_token": tok, "username": "admin", "password": "AdminTest123!"})
r = ca.get("/admin/")
check("관리자 로그인 및 대시보드 접근", r.status_code == 200)

# 관리자: bob 휴면 처리 → bob 접근 차단
bob_id = db.execute("SELECT id FROM user WHERE username='bob'").fetchone()[0]
tok = get_csrf(ca, "/admin/users")
ca.post(f"/admin/users/{bob_id}/status", data={"csrf_token": tok, "action": "dormant"})
db2 = sqlite3.connect("market.db")
st = db2.execute("SELECT status FROM user WHERE username='bob'").fetchone()[0]
check("관리자 휴면 처리", st == "dormant")
r = c2.get("/dashboard")
check("휴면 유저 세션 즉시 차단", r.status_code == 302)

# 회원가입으로 admin role 획득 불가 검증 (폼에 role 필드를 넣어도 무시)
cz = app.test_client()
tok = get_csrf(cz, "/register")
cz.post("/register", data={"csrf_token": tok, "username": "mallory", "password": "password123", "password2": "password123", "role": "admin"})
role = db2.execute("SELECT role FROM user WHERE username='mallory'").fetchone()[0]
check("가입 폼 role 주입 무시(항상 user)", role == "user")

print()
fails = [r for r in results if not r[1]]
print(f"총 {len(results)}건 중 통과 {len(results) - len(fails)}건, 실패 {len(fails)}건")
sys.exit(1 if fails else 0)
