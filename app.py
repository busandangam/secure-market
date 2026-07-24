"""Tiny Second-hand Shopping Platform — 애플리케이션 엔트리포인트.

보안 참고:
- CSRFProtect 전역 적용: 모든 POST에 CSRF 토큰 필수. (NFR-1-4)
- debug 모드는 환경변수 FLASK_DEBUG=1일 때만. 운영 기본값 off. (NFR-1-10)
- 커스텀 에러 페이지로 내부 정보 미노출. (NFR-1-10)
- Jinja2 autoescape는 기본 활성 상태 유지, 템플릿에서 |safe 사용 금지. (NFR-1-3)
"""
import os

from flask import Flask, jsonify, render_template, session, redirect, url_for
from flask_socketio import SocketIO
from flask_wtf import CSRFProtect
from flask_wtf.csrf import CSRFError

import config
import db as database
from auth import bp as auth_bp, current_user
from chat import register_chat_events
from routes.product import bp as product_bp
from routes.user_misc import bp as user_misc_bp
from routes.admin import bp as admin_bp

app = Flask(__name__)
app.config.from_object(config)

csrf = CSRFProtect(app)
socketio = SocketIO(app)

app.register_blueprint(auth_bp)
app.register_blueprint(product_bp)
app.register_blueprint(user_misc_bp)
app.register_blueprint(admin_bp)

app.teardown_appcontext(database.close_db)
register_chat_events(socketio)

os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
database.init_db(app)


@app.context_processor
def inject_user():
    """모든 템플릿에서 현재 사용자 접근 가능."""
    return {"current_user": current_user()}


@app.route("/")
def index():
    if session.get("user_id"):
        return redirect(url_for("product.dashboard"))
    return render_template("index.html")


# ----- 에러 핸들러: 내부 정보 노출 방지 -----

@app.errorhandler(403)
def forbidden(_e):
    return render_template("error.html", code=403, message="접근 권한이 없습니다."), 403


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, message="페이지를 찾을 수 없습니다."), 404


@app.errorhandler(413)
def too_large(_e):
    return render_template("error.html", code=413, message="업로드 파일이 너무 큽니다. (최대 2MB)"), 413


@app.errorhandler(500)
def server_error(_e):
    return render_template("error.html", code=500, message="서버 오류가 발생했습니다."), 500


@app.errorhandler(CSRFError)
def csrf_error(_e):
    return render_template("error.html", code=400, message="유효하지 않은 요청입니다. (CSRF 검증 실패)"), 400


if __name__ == "__main__":
    debug = os.environ.get("FLASK_DEBUG") == "1"
    socketio.run(app, host="0.0.0.0", port=5000, debug=debug,
                 allow_unsafe_werkzeug=True)
