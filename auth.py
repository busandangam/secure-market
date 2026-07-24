"""인증/인가.

보안 참고:
- 비밀번호는 bcrypt 해시로만 저장. (NFR-1-1)
- 로그인 실패 메시지는 아이디/비밀번호 구분 없이 통일. (계정 존재 여부 노출 방지, NFR-1-10)
- 로그인 실패 횟수 제한으로 무차별 대입 완화. (NFR-1-11)
- 로그인 성공 시 세션 재발급으로 세션 고정(session fixation) 방지.
- 휴면(dormant) 계정은 로그인 거부. (FR-4-4)
"""
import time
from functools import wraps

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   session, url_for)

import config
from db import check_password, get_db, hash_password, new_id, now_iso
from validators import validate_password, validate_username

bp = Blueprint("auth", __name__)

# (ip, username) -> [실패 시각들]  ※ 단일 프로세스 가정의 인메모리 저장
_login_failures = {}


def _is_locked(key) -> bool:
    now = time.time()
    fails = [t for t in _login_failures.get(key, []) if now - t < config.LOGIN_LOCK_SECONDS]
    _login_failures[key] = fails
    return len(fails) >= config.LOGIN_MAX_ATTEMPTS


def _record_failure(key):
    _login_failures.setdefault(key, []).append(time.time())


def _clear_failures(key):
    _login_failures.pop(key, None)


def current_user():
    """세션의 user_id로 사용자 행을 조회. 없으면 None."""
    uid = session.get("user_id")
    if not uid:
        return None
    return get_db().execute("SELECT * FROM user WHERE id = ?", (uid,)).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None:
            flash("로그인이 필요합니다.")
            return redirect(url_for("auth.login"))
        if user["status"] == "dormant":
            # 세션 유지 중 휴면 전환된 경우도 즉시 차단
            session.clear()
            flash("휴면 계정입니다. 관리자에게 문의하세요.")
            return redirect(url_for("auth.login"))
        request.user = user
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if request.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@bp.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("product.dashboard"))
    if request.method == "POST":
        username, err = validate_username(request.form.get("username", ""))
        if err:
            flash(err)
            return render_template("register.html"), 400
        password, err = validate_password(request.form.get("password", ""))
        if err:
            flash(err)
            return render_template("register.html"), 400
        if request.form.get("password") != request.form.get("password2"):
            flash("비밀번호 확인이 일치하지 않습니다.")
            return render_template("register.html"), 400

        db = get_db()
        # 아이디 중복 검사 (FR-1-2). UNIQUE 제약이 최종 방어선.
        if db.execute("SELECT 1 FROM user WHERE username = ?", (username,)).fetchone():
            flash("이미 사용 중인 계정명입니다.")
            return render_template("register.html"), 400

        # role은 사용자 입력에서 절대 받지 않는다. 항상 'user'. (FR-7-5)
        db.execute(
            "INSERT INTO user (id, username, password, bio, balance, role, status, created_at) "
            "VALUES (?, ?, ?, '', ?, 'user', 'active', ?)",
            (new_id(), username, hash_password(password), config.INITIAL_BALANCE, now_iso()),
        )
        db.commit()
        flash("회원가입이 완료되었습니다. 로그인해주세요.")
        return redirect(url_for("auth.login"))
    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("product.dashboard"))
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        key = (request.remote_addr, username)

        if _is_locked(key):
            flash("로그인 시도가 너무 많습니다. 잠시 후 다시 시도하세요.")
            return render_template("login.html"), 429

        user = get_db().execute(
            "SELECT * FROM user WHERE username = ?", (username,)
        ).fetchone()

        # 실패 사유를 구분하지 않는다 (계정 존재 여부 노출 방지)
        if user is None or not check_password(password, user["password"]):
            _record_failure(key)
            flash("아이디 또는 비밀번호가 올바르지 않습니다.")
            return render_template("login.html"), 401

        if user["status"] == "dormant":
            flash("휴면 계정입니다. 관리자에게 문의하세요.")
            return render_template("login.html"), 403

        _clear_failures(key)
        session.clear()  # 세션 고정 방지: 로그인 시 새 세션
        session["user_id"] = user["id"]
        return redirect(url_for("product.dashboard"))
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("로그아웃되었습니다.")
    return redirect(url_for("index"))
