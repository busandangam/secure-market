"""데이터베이스 연결 및 스키마.

보안 참고:
- 모든 질의는 파라미터 바인딩(?)만 사용한다. (NFR-1-2, SQL Injection 방지)
- price/balance/amount는 INTEGER + CHECK 제약. (베이스 코드의 price TEXT 저장 문제 수정)
- report에 UNIQUE(reporter_id, target_id)로 중복 신고를 DB 레벨에서 차단. (FR-4-5)
- 관리자 계정은 회원가입 폼이 아닌 서버 부트스트랩으로만 생성. (FR-7-5)
"""
import os
import sqlite3
import uuid
from datetime import datetime, timezone

import bcrypt
from flask import g

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS user (
    id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    bio TEXT NOT NULL DEFAULT '',
    balance INTEGER NOT NULL DEFAULT 0 CHECK (balance >= 0),
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'dormant')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS product (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    price INTEGER NOT NULL CHECK (price >= 0),
    image_path TEXT,
    seller_id TEXT NOT NULL REFERENCES user (id),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'blocked')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS report (
    id TEXT PRIMARY KEY,
    reporter_id TEXT NOT NULL REFERENCES user (id),
    target_type TEXT NOT NULL CHECK (target_type IN ('user', 'product')),
    target_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted', 'rejected')),
    created_at TEXT NOT NULL,
    UNIQUE (reporter_id, target_id)
);

CREATE TABLE IF NOT EXISTS transfer (
    id TEXT PRIMARY KEY,
    sender_id TEXT NOT NULL REFERENCES user (id),
    receiver_id TEXT NOT NULL REFERENCES user (id),
    amount INTEGER NOT NULL CHECK (amount > 0),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS private_message (
    id TEXT PRIMARY KEY,
    sender_id TEXT NOT NULL REFERENCES user (id),
    receiver_id TEXT NOT NULL REFERENCES user (id),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def new_id() -> str:
    return str(uuid.uuid4())


def get_db() -> sqlite3.Connection:
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(config.DATABASE)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
    return db


def close_db(_exception=None):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def check_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def init_db(app):
    """테이블 생성 및 초기 관리자 계정 부트스트랩."""
    with app.app_context():
        db = get_db()
        db.executescript(SCHEMA)

        # 초기 관리자: 회원가입 폼으로는 절대 생성 불가 (FR-7-5)
        row = db.execute("SELECT 1 FROM user WHERE role = 'admin' LIMIT 1").fetchone()
        if row is None:
            admin_pw = os.environ.get("ADMIN_PASSWORD")
            generated = False
            if not admin_pw:
                import secrets
                admin_pw = secrets.token_urlsafe(12)
                generated = True
            db.execute(
                "INSERT INTO user (id, username, password, bio, balance, role, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'admin', 'active', ?)",
                (new_id(), "admin", hash_password(admin_pw), "플랫폼 관리자",
                 config.INITIAL_BALANCE, now_iso()),
            )
            db.commit()
            if generated:
                # 콘솔에 1회 출력 (하드코딩된 기본 비밀번호를 두지 않기 위함)
                print(f"[init] 관리자 계정 생성: username=admin password={admin_pw}")
            else:
                print("[init] 관리자 계정 생성: username=admin (ADMIN_PASSWORD 환경변수 사용)")
        db.commit()
