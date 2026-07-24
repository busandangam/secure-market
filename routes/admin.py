"""관리자 기능: 사용자/상품/신고 관리. (FR-7)

보안 참고:
- 모든 라우트에 admin_required 적용. (NFR-1-5)
- 상태 변경은 전부 POST + CSRF 토큰. (NFR-1-4)
- 관리자 자신/타 관리자 계정은 휴면 처리 불가.
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from auth import admin_required
from db import get_db
from routes.user_misc import _apply_sanctions

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@admin_required
def dashboard():
    db = get_db()
    stats = {
        "users": db.execute("SELECT COUNT(*) AS c FROM user").fetchone()["c"],
        "dormant": db.execute("SELECT COUNT(*) AS c FROM user WHERE status='dormant'").fetchone()["c"],
        "products": db.execute("SELECT COUNT(*) AS c FROM product").fetchone()["c"],
        "blocked": db.execute("SELECT COUNT(*) AS c FROM product WHERE status='blocked'").fetchone()["c"],
        "reports_pending": db.execute("SELECT COUNT(*) AS c FROM report WHERE status='pending'").fetchone()["c"],
    }
    return render_template("admin/dashboard.html", stats=stats)


# ---------- 사용자 관리 ----------

@bp.route("/users")
@admin_required
def users():
    rows = get_db().execute(
        "SELECT id, username, role, status, balance, created_at FROM user ORDER BY created_at"
    ).fetchall()
    return render_template("admin/users.html", users=rows)


@bp.route("/users/<user_id>/status", methods=["POST"])
@admin_required
def user_status(user_id):
    action = request.form.get("action")
    if action not in ("dormant", "active"):
        abort(400)
    db = get_db()
    target = db.execute("SELECT * FROM user WHERE id = ?", (user_id,)).fetchone()
    if target is None:
        abort(404)
    if target["role"] == "admin":
        flash("관리자 계정은 상태를 변경할 수 없습니다.")
        return redirect(url_for("admin.users"))
    db.execute("UPDATE user SET status = ? WHERE id = ?", (action, user_id))
    db.commit()
    flash(f"'{target['username']}' 계정을 {'휴면' if action == 'dormant' else '활성'} 처리했습니다.")
    return redirect(url_for("admin.users"))


# ---------- 상품 관리 ----------

@bp.route("/products")
@admin_required
def products():
    rows = get_db().execute(
        "SELECT p.*, u.username AS seller_name FROM product p "
        "JOIN user u ON u.id = p.seller_id ORDER BY p.created_at DESC"
    ).fetchall()
    return render_template("admin/products.html", products=rows)


@bp.route("/products/<product_id>/status", methods=["POST"])
@admin_required
def product_status(product_id):
    action = request.form.get("action")
    if action not in ("blocked", "active"):
        abort(400)
    db = get_db()
    if db.execute("SELECT 1 FROM product WHERE id = ?", (product_id,)).fetchone() is None:
        abort(404)
    db.execute("UPDATE product SET status = ? WHERE id = ?", (action, product_id))
    db.commit()
    flash("상품 상태를 변경했습니다.")
    return redirect(url_for("admin.products"))


# ---------- 신고 관리 ----------

@bp.route("/reports")
@admin_required
def reports():
    rows = get_db().execute(
        "SELECT r.*, u.username AS reporter_name FROM report r "
        "JOIN user u ON u.id = r.reporter_id ORDER BY r.created_at DESC"
    ).fetchall()
    return render_template("admin/reports.html", reports=rows)


@bp.route("/reports/<report_id>/resolve", methods=["POST"])
@admin_required
def resolve_report(report_id):
    action = request.form.get("action")
    if action not in ("accepted", "rejected"):
        abort(400)
    db = get_db()
    r = db.execute("SELECT * FROM report WHERE id = ?", (report_id,)).fetchone()
    if r is None:
        abort(404)
    db.execute("UPDATE report SET status = ? WHERE id = ?", (action, report_id))
    # 기각 시 누적 수가 줄어들 수 있으므로 제재 상태 재평가는 하지 않고,
    # 필요하면 관리자가 사용자/상품 관리에서 직접 해제한다. (운영 단순화)
    _apply_sanctions(db, r["target_type"], r["target_id"])
    db.commit()
    flash("신고를 처리했습니다.")
    return redirect(url_for("admin.reports"))
