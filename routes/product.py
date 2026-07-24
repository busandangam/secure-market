"""상품 관리: 등록/조회/상세/수정/삭제/검색 + 이미지 업로드.

보안 참고:
- 수정/삭제는 소유자(또는 삭제는 관리자) 검증. (NFR-1-6, IDOR 방지)
- 이미지 업로드: 확장자 화이트리스트 + UUID 파일명 + 크기 제한. (NFR-1-9)
- 검색어는 LIKE 메타문자 이스케이프 후 파라미터 바인딩. (NFR-1-2)
- 차단(blocked) 상품은 일반 사용자에게 비노출. (FR-4-3, FR-6-2)
"""
import os
import uuid

from flask import (Blueprint, abort, current_app, flash, redirect,
                   render_template, request, send_from_directory, url_for)

import config
from auth import login_required
from db import get_db, new_id, now_iso
from validators import escape_like, parse_positive_int, validate_text

bp = Blueprint("product", __name__)


def _save_image(file):
    """업로드 이미지 검증 및 저장. 반환: (저장 파일명 or None, 오류 or None)"""
    if file is None or file.filename == "":
        return None, None  # 이미지는 선택 사항
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in config.ALLOWED_EXTENSIONS:
        return None, "허용되지 않는 파일 형식입니다. (png/jpg/jpeg/gif/webp)"
    # 원본 파일명은 사용하지 않고 UUID로 대체 (경로 조작·이름 충돌 방지)
    fname = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(config.UPLOAD_FOLDER, fname))
    return fname, None


@bp.route("/uploads/<path:filename>")
@login_required
def uploaded_file(filename):
    # send_from_directory가 디렉터리 탈출을 차단한다
    return send_from_directory(config.UPLOAD_FOLDER, filename)


@bp.route("/dashboard")
@login_required
def dashboard():
    q = (request.args.get("q") or "").strip()
    q, err = validate_text("search", q)
    if err:
        q = ""
    db = get_db()
    if q:
        pattern = f"%{escape_like(q)}%"
        products = db.execute(
            "SELECT p.*, u.username AS seller_name FROM product p "
            "JOIN user u ON u.id = p.seller_id "
            "WHERE p.status = 'active' AND p.title LIKE ? ESCAPE '\\' "
            "ORDER BY p.created_at DESC",
            (pattern,),
        ).fetchall()
    else:
        products = db.execute(
            "SELECT p.*, u.username AS seller_name FROM product p "
            "JOIN user u ON u.id = p.seller_id "
            "WHERE p.status = 'active' ORDER BY p.created_at DESC"
        ).fetchall()
    return render_template("dashboard.html", products=products, q=q, user=request.user)


@bp.route("/product/new", methods=["GET", "POST"])
@login_required
def new_product():
    if request.method == "POST":
        title, err = validate_text("title", request.form.get("title", ""))
        if err:
            flash("상품명: " + err)
            return render_template("product_form.html", mode="new"), 400
        description, err = validate_text("description", request.form.get("description", ""))
        if err:
            flash("설명: " + err)
            return render_template("product_form.html", mode="new"), 400
        price, err = parse_positive_int(request.form.get("price", ""), allow_zero=True)
        if err:
            flash("가격: " + err)
            return render_template("product_form.html", mode="new"), 400
        image_path, err = _save_image(request.files.get("image"))
        if err:
            flash(err)
            return render_template("product_form.html", mode="new"), 400

        db = get_db()
        db.execute(
            "INSERT INTO product (id, title, description, price, image_path, seller_id, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'active', ?)",
            (new_id(), title, description, price, image_path, request.user["id"], now_iso()),
        )
        db.commit()
        flash("상품이 등록되었습니다.")
        return redirect(url_for("product.my_products"))
    return render_template("product_form.html", mode="new")


def _get_product_or_404(product_id):
    row = get_db().execute(
        "SELECT p.*, u.username AS seller_name FROM product p "
        "JOIN user u ON u.id = p.seller_id WHERE p.id = ?",
        (product_id,),
    ).fetchone()
    if row is None:
        abort(404)
    return row


@bp.route("/product/<product_id>")
@login_required
def detail(product_id):
    p = _get_product_or_404(product_id)
    # 차단 상품은 관리자만 열람 가능 (FR-4-3)
    if p["status"] == "blocked" and request.user["role"] != "admin":
        abort(404)
    return render_template("product_detail.html", p=p, user=request.user)


@bp.route("/product/<product_id>/edit", methods=["GET", "POST"])
@login_required
def edit(product_id):
    p = _get_product_or_404(product_id)
    if p["seller_id"] != request.user["id"]:  # 소유자 검증 (IDOR 방지)
        abort(403)
    if request.method == "POST":
        title, err = validate_text("title", request.form.get("title", ""))
        if err:
            flash("상품명: " + err)
            return render_template("product_form.html", mode="edit", p=p), 400
        description, err = validate_text("description", request.form.get("description", ""))
        if err:
            flash("설명: " + err)
            return render_template("product_form.html", mode="edit", p=p), 400
        price, err = parse_positive_int(request.form.get("price", ""), allow_zero=True)
        if err:
            flash("가격: " + err)
            return render_template("product_form.html", mode="edit", p=p), 400
        image_path, err = _save_image(request.files.get("image"))
        if err:
            flash(err)
            return render_template("product_form.html", mode="edit", p=p), 400

        db = get_db()
        if image_path:
            db.execute(
                "UPDATE product SET title = ?, description = ?, price = ?, image_path = ? WHERE id = ?",
                (title, description, price, image_path, product_id),
            )
        else:
            db.execute(
                "UPDATE product SET title = ?, description = ?, price = ? WHERE id = ?",
                (title, description, price, product_id),
            )
        db.commit()
        flash("상품이 수정되었습니다.")
        return redirect(url_for("product.detail", product_id=product_id))
    return render_template("product_form.html", mode="edit", p=p)


@bp.route("/product/<product_id>/delete", methods=["POST"])
@login_required
def delete(product_id):
    p = _get_product_or_404(product_id)
    # 소유자 또는 관리자만 삭제 가능
    if p["seller_id"] != request.user["id"] and request.user["role"] != "admin":
        abort(403)
    db = get_db()
    db.execute("DELETE FROM product WHERE id = ?", (product_id,))
    db.commit()
    flash("상품이 삭제되었습니다.")
    if request.user["role"] == "admin" and p["seller_id"] != request.user["id"]:
        return redirect(url_for("admin.products"))
    return redirect(url_for("product.my_products"))


@bp.route("/my-products")
@login_required
def my_products():
    products = get_db().execute(
        "SELECT * FROM product WHERE seller_id = ? ORDER BY created_at DESC",
        (request.user["id"],),
    ).fetchall()
    return render_template("my_products.html", products=products)
