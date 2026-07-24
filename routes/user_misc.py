"""마이페이지/프로필 조회 + 신고 + 송금.

보안 참고:
- 비밀번호 변경 시 현재 비밀번호 재확인. (세션 탈취 시 피해 축소)
- 신고: 사유 필수, 자기 자신 신고 금지, UNIQUE 제약으로 중복 신고 차단,
  임계값 도달 시 자동 제재. (FR-4)
- 송금: 서버 측 금액 재검증 + BEGIN IMMEDIATE 트랜잭션 + 조건부 UPDATE로
  잔액 부족/경합 상황 방어. (FR-5, NFR-1-12)
"""
import sqlite3

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   url_for)

import config
from auth import login_required
from db import check_password, get_db, hash_password, new_id, now_iso
from validators import parse_positive_int, validate_password, validate_text

bp = Blueprint("user_misc", __name__)


# ---------- 마이페이지 / 프로필 ----------

@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    db = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "bio":
            bio, err = validate_text("bio", request.form.get("bio", ""))
            if err:
                flash("소개글: " + err)
                return redirect(url_for("user_misc.profile"))
            db.execute("UPDATE user SET bio = ? WHERE id = ?", (bio, request.user["id"]))
            db.commit()
            flash("소개글이 수정되었습니다.")
        elif action == "password":
            if not check_password(request.form.get("current_password", ""),
                                  request.user["password"]):
                flash("현재 비밀번호가 올바르지 않습니다.")
                return redirect(url_for("user_misc.profile"))
            new_pw, err = validate_password(request.form.get("new_password", ""))
            if err:
                flash(err)
                return redirect(url_for("user_misc.profile"))
            db.execute("UPDATE user SET password = ? WHERE id = ?",
                       (hash_password(new_pw), request.user["id"]))
            db.commit()
            flash("비밀번호가 변경되었습니다.")
        return redirect(url_for("user_misc.profile"))
    return render_template("profile.html", user=request.user)


@bp.route("/user/<user_id>")
@login_required
def user_profile(user_id):
    u = get_db().execute(
        "SELECT id, username, bio, status, created_at FROM user WHERE id = ?",
        (user_id,),
    ).fetchone()
    if u is None:
        abort(404)
    products = get_db().execute(
        "SELECT * FROM product WHERE seller_id = ? AND status = 'active' "
        "ORDER BY created_at DESC",
        (user_id,),
    ).fetchall()
    return render_template("user_profile.html", u=u, products=products)


# ---------- 신고 ----------

def _apply_sanctions(db, target_type, target_id):
    """누적 신고(기각 제외)가 임계값 이상이면 자동 제재."""
    count = db.execute(
        "SELECT COUNT(*) AS c FROM report "
        "WHERE target_id = ? AND target_type = ? AND status != 'rejected'",
        (target_id, target_type),
    ).fetchone()["c"]
    if target_type == "product" and count >= config.REPORT_THRESHOLD_PRODUCT:
        db.execute("UPDATE product SET status = 'blocked' WHERE id = ?", (target_id,))
    elif target_type == "user" and count >= config.REPORT_THRESHOLD_USER:
        # 관리자 계정은 신고 누적으로 휴면 전환되지 않도록 방어
        db.execute(
            "UPDATE user SET status = 'dormant' WHERE id = ? AND role != 'admin'",
            (target_id,),
        )


@bp.route("/report", methods=["GET", "POST"])
@login_required
def report():
    db = get_db()
    if request.method == "POST":
        target_type = request.form.get("target_type", "")
        target_id = (request.form.get("target_id") or "").strip()
        reason, err = validate_text("reason", request.form.get("reason", ""))
        if err:
            flash("신고 사유: " + err)
            return redirect(url_for("user_misc.report"))
        if target_type not in ("user", "product"):
            flash("신고 대상 유형이 올바르지 않습니다.")
            return redirect(url_for("user_misc.report"))

        # 대상 존재 확인
        table = "user" if target_type == "user" else "product"
        exists = db.execute(f"SELECT 1 FROM {table} WHERE id = ?", (target_id,)).fetchone()
        # ↑ table은 위에서 화이트리스트로 고정된 값만 사용 (외부 입력 아님)
        if not exists:
            flash("존재하지 않는 대상입니다.")
            return redirect(url_for("user_misc.report"))
        if target_type == "user" and target_id == request.user["id"]:
            flash("자기 자신은 신고할 수 없습니다.")
            return redirect(url_for("user_misc.report"))

        try:
            db.execute(
                "INSERT INTO report (id, reporter_id, target_type, target_id, reason, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'pending', ?)",
                (new_id(), request.user["id"], target_type, target_id, reason, now_iso()),
            )
        except sqlite3.IntegrityError:
            flash("이미 신고한 대상입니다.")  # UNIQUE(reporter_id, target_id)
            return redirect(url_for("user_misc.report"))

        _apply_sanctions(db, target_type, target_id)
        db.commit()
        flash("신고가 접수되었습니다.")
        return redirect(url_for("product.dashboard"))

    # GET: 쿼리스트링으로 대상 미리 채우기 지원 (?type=product&id=...)
    pre_type = request.args.get("type", "")
    pre_id = request.args.get("id", "")
    return render_template("report.html", pre_type=pre_type, pre_id=pre_id)


# ---------- 1:1 채팅 페이지 ----------

@bp.route("/chat/<peer_id>")
@login_required
def private_chat(peer_id):
    db = get_db()
    peer = db.execute(
        "SELECT id, username FROM user WHERE id = ?", (peer_id,)
    ).fetchone()
    if peer is None or peer["id"] == request.user["id"]:
        abort(404)
    # 두 당사자 간 이전 대화만 조회 (다른 사람 대화는 접근 불가)
    messages = db.execute(
        "SELECT m.*, s.username AS sender_name FROM private_message m "
        "JOIN user s ON s.id = m.sender_id "
        "WHERE (m.sender_id = ? AND m.receiver_id = ?) "
        "   OR (m.sender_id = ? AND m.receiver_id = ?) "
        "ORDER BY m.created_at",
        (request.user["id"], peer_id, peer_id, request.user["id"]),
    ).fetchall()
    return render_template("chat_private.html", peer=peer, messages=messages,
                           me=request.user)


# ---------- 송금 ----------

@bp.route("/transfer", methods=["GET", "POST"])
@login_required
def transfer():
    db = get_db()
    if request.method == "POST":
        receiver_name = (request.form.get("receiver") or "").strip()
        amount, err = parse_positive_int(request.form.get("amount", ""))
        if err:
            flash("금액: " + err)
            return redirect(url_for("user_misc.transfer"))

        receiver = db.execute(
            "SELECT id, username, status FROM user WHERE username = ?", (receiver_name,)
        ).fetchone()
        if receiver is None:
            flash("존재하지 않는 사용자입니다.")
            return redirect(url_for("user_misc.transfer"))
        if receiver["id"] == request.user["id"]:
            flash("자기 자신에게는 송금할 수 없습니다.")
            return redirect(url_for("user_misc.transfer"))

        # 원자적 송금 처리 (설계 5-1)
        try:
            db.execute("BEGIN IMMEDIATE")
            cur = db.execute(
                "UPDATE user SET balance = balance - ? WHERE id = ? AND balance >= ?",
                (amount, request.user["id"], amount),
            )
            if cur.rowcount == 0:  # 잔액 부족 (경합 포함)
                db.rollback()
                flash("잔액이 부족합니다.")
                return redirect(url_for("user_misc.transfer"))
            db.execute(
                "UPDATE user SET balance = balance + ? WHERE id = ?",
                (amount, receiver["id"]),
            )
            db.execute(
                "INSERT INTO transfer (id, sender_id, receiver_id, amount, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (new_id(), request.user["id"], receiver["id"], amount, now_iso()),
            )
            db.commit()
        except sqlite3.Error:
            db.rollback()
            flash("송금 처리 중 오류가 발생했습니다.")
            return redirect(url_for("user_misc.transfer"))

        flash(f"{receiver['username']}님에게 {amount}포인트를 송금했습니다.")
        return redirect(url_for("user_misc.transfer"))

    history = db.execute(
        "SELECT t.*, s.username AS sender_name, r.username AS receiver_name "
        "FROM transfer t "
        "JOIN user s ON s.id = t.sender_id "
        "JOIN user r ON r.id = t.receiver_id "
        "WHERE t.sender_id = ? OR t.receiver_id = ? "
        "ORDER BY t.created_at DESC LIMIT 50",
        (request.user["id"], request.user["id"]),
    ).fetchall()
    # 잔액은 최신값으로 다시 조회
    me = db.execute("SELECT balance FROM user WHERE id = ?", (request.user["id"],)).fetchone()
    pre_receiver = request.args.get("to", "")
    return render_template("transfer.html", history=history,
                           balance=me["balance"], me=request.user,
                           pre_receiver=pre_receiver)
