"""실시간 채팅 (Flask-SocketIO).

- 전체 채팅: 브로드캐스트만, DB 저장 없음. (설계 2-2)
- 1:1 채팅: room 기반, DB 저장. 당사자만 입장 가능.

보안 참고:
- 발신자 이름은 클라이언트가 보낸 값을 쓰지 않고 서버 세션에서 확인. (위장 방지)
- 미로그인/휴면 사용자는 연결 거부.
- 메시지 길이 서버 측 검증. XSS는 클라이언트에서 textContent로 렌더링 + 서버는 원문 저장.
- 1:1 room 이름은 두 사용자 id 정렬로 결정하며, 입장 시 당사자인지 검증. (IDOR 방지)
"""
from flask import request, session
from flask_socketio import emit, join_room

from db import get_db, new_id, now_iso
from validators import validate_text


def _session_user():
    uid = session.get("user_id")
    if not uid:
        return None
    user = get_db().execute("SELECT * FROM user WHERE id = ?", (uid,)).fetchone()
    if user is None or user["status"] == "dormant":
        return None
    return user


def private_room(a: str, b: str) -> str:
    return "pm:" + ":".join(sorted([a, b]))


def register_chat_events(socketio):
    @socketio.on("connect")
    def on_connect():
        if _session_user() is None:
            return False  # 연결 거부

    # ----- 전체 채팅 -----
    @socketio.on("global_message")
    def on_global_message(data):
        user = _session_user()
        if user is None:
            return
        content, err = validate_text("message", (data or {}).get("content", ""))
        if err:
            return
        emit("global_message",
             {"sender": user["username"], "content": content},
             broadcast=True)

    # ----- 1:1 채팅 -----
    @socketio.on("join_private")
    def on_join_private(data):
        user = _session_user()
        if user is None:
            return
        peer_id = (data or {}).get("peer_id", "")
        peer = get_db().execute("SELECT id FROM user WHERE id = ?", (peer_id,)).fetchone()
        if peer is None or peer_id == user["id"]:
            return
        join_room(private_room(user["id"], peer_id))

    @socketio.on("private_message")
    def on_private_message(data):
        user = _session_user()
        if user is None:
            return
        peer_id = (data or {}).get("peer_id", "")
        content, err = validate_text("message", (data or {}).get("content", ""))
        if err:
            return
        db = get_db()
        peer = db.execute("SELECT id FROM user WHERE id = ?", (peer_id,)).fetchone()
        if peer is None or peer_id == user["id"]:
            return
        db.execute(
            "INSERT INTO private_message (id, sender_id, receiver_id, content, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (new_id(), user["id"], peer_id, content, now_iso()),
        )
        db.commit()
        emit("private_message",
             {"sender": user["username"], "content": content},
             room=private_room(user["id"], peer_id))
