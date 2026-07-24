import os
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "output" / "pdf"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_PDF = OUT_DIR / "[WHS][secure-coding][09반]김진영(9078).pdf"

FONT_REGULAR = r"C:\Windows\Fonts\malgun.ttf"
FONT_BOLD = r"C:\Windows\Fonts\malgunbd.ttf"

if os.path.exists(FONT_REGULAR):
    pdfmetrics.registerFont(TTFont("Malgun", FONT_REGULAR))
    pdfmetrics.registerFont(TTFont("Malgun-Bold", FONT_BOLD))
    BASE_FONT = "Malgun"
    BOLD_FONT = "Malgun-Bold"
else:
    BASE_FONT = "Helvetica"
    BOLD_FONT = "Helvetica-Bold"


styles = getSampleStyleSheet()
styles.add(
    ParagraphStyle(
        name="KTitle",
        parent=styles["Title"],
        fontName=BOLD_FONT,
        fontSize=20,
        leading=28,
        alignment=TA_CENTER,
        spaceAfter=12,
    )
)
styles.add(
    ParagraphStyle(
        name="KH1",
        parent=styles["Heading1"],
        fontName=BOLD_FONT,
        fontSize=15,
        leading=21,
        textColor=colors.HexColor("#1F4E79"),
        spaceBefore=12,
        spaceAfter=7,
    )
)
styles.add(
    ParagraphStyle(
        name="KH2",
        parent=styles["Heading2"],
        fontName=BOLD_FONT,
        fontSize=12,
        leading=17,
        textColor=colors.HexColor("#2F5597"),
        spaceBefore=8,
        spaceAfter=5,
    )
)
styles.add(
    ParagraphStyle(
        name="KBody",
        parent=styles["BodyText"],
        fontName=BASE_FONT,
        fontSize=9.6,
        leading=15,
        spaceAfter=5,
    )
)
styles.add(
    ParagraphStyle(
        name="KSmall",
        parent=styles["BodyText"],
        fontName=BASE_FONT,
        fontSize=8.4,
        leading=12,
        spaceAfter=3,
    )
)
styles.add(
    ParagraphStyle(
        name="KCode",
        parent=styles["Code"],
        fontName=BASE_FONT,
        fontSize=8.2,
        leading=11,
        backColor=colors.HexColor("#F6F8FA"),
        borderColor=colors.HexColor("#D0D7DE"),
        borderWidth=0.4,
        borderPadding=5,
        spaceBefore=4,
        spaceAfter=6,
    )
)


def p(text, style="KBody"):
    text = (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", "<br/>")
    )
    return Paragraph(text, styles[style])


def bullets(items):
    story = []
    for item in items:
        story.append(p(f"- {item}", "KBody"))
    return story


def table(rows, widths=None):
    converted = [[p(str(cell), "KSmall") for cell in row] for row in rows]
    t = Table(converted, colWidths=widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9EAF7")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#17365D")),
                ("FONTNAME", (0, 0), (-1, 0), BOLD_FONT),
                ("FONTNAME", (0, 1), (-1, -1), BASE_FONT),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B7C9D6")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def header_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont(BASE_FONT, 8)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawString(18 * mm, 12 * mm, "Tiny Second-hand Shopping Platform 개발 보고서")
    canvas.drawRightString(192 * mm, 12 * mm, f"{doc.page}")
    canvas.restoreState()


def build_story():
    story = [p("Tiny Second-hand Shopping Platform 개발 보고서", "KTitle")]
    story.append(p("시큐어 코딩 원칙을 적용한 Flask 기반 중고거래 웹 플랫폼 개발 결과 보고서", "KBody"))
    story.append(Spacer(1, 5 * mm))

    story.append(p("1. 프로젝트 개요", "KH1"))
    story += bullets(
        [
            "과제명: Tiny Second-hand Shopping Platform",
            "개발 목적: 중고거래 플랫폼의 핵심 기능 구현과 보안 약점 개선",
            "기술 스택: Python, Flask, Flask-SocketIO, Flask-WTF, SQLite, bcrypt",
            "GitHub repository: https://github.com/busandangam/secure-market",
            "README.md에 환경 설정, 실행 방법, 테스트 방법 명시",
        ]
    )

    story.append(p("2. 요구사항 분석", "KH1"))
    story.append(
        table(
            [
                ["영역", "요구사항", "구현 결과"],
                ["회원", "회원가입, 로그인, 로그아웃, 마이페이지", "중복 검사, bcrypt 저장, 소개글/비밀번호 변경"],
                ["상품", "등록, 목록, 검색, 상세, 수정, 삭제", "소유자 검증, 이미지 업로드, 차단 상품 비노출"],
                ["채팅", "사용자 간 소통", "전체 실시간 채팅과 1:1 채팅"],
                ["신고", "신고와 자동 제재", "중복 신고 차단, 3회 누적 시 상품 차단/사용자 휴면"],
                ["송금", "포인트 이동", "트랜잭션 기반 송금과 내역 조회"],
                ["관리자", "사용자/상품/신고 관리", "관리자 전용 페이지와 상태 변경 기능"],
                ["보안", "취약점 최소화", "SQLi, XSS, CSRF, IDOR, 세션, 업로드, 트랜잭션 방어"],
            ],
            [25 * mm, 55 * mm, 90 * mm],
        )
    )

    story.append(p("3. 시스템 설계", "KH1"))
    story.append(p("3.1 애플리케이션 구조", "KH2"))
    story += bullets(
        [
            "app.py: 애플리케이션 초기화, CSRF, 에러 핸들러, Blueprint 등록",
            "auth.py: 회원가입, 로그인, 로그아웃, 인증/인가 데코레이터",
            "routes/product.py: 상품 CRUD, 검색, 이미지 업로드",
            "routes/user_misc.py: 프로필, 신고, 1:1 채팅 페이지, 송금",
            "routes/admin.py: 관리자 대시보드, 사용자/상품/신고 관리",
            "chat.py: SocketIO 기반 전체 채팅 및 1:1 채팅 이벤트",
            "db.py: SQLite 연결, 스키마, 비밀번호 해시, 관리자 초기화",
            "validators.py: 사용자 입력 검증과 LIKE 검색어 이스케이프",
        ]
    )
    story.append(p("3.2 데이터베이스 설계", "KH2"))
    story.append(
        table(
            [
                ["테이블", "주요 컬럼", "목적"],
                ["user", "id, username, password, bio, balance, role, status", "회원, 관리자, 휴면 상태, 포인트 관리"],
                ["product", "id, title, description, price, image_path, seller_id, status", "상품과 판매자, 차단 상태 관리"],
                ["report", "reporter_id, target_type, target_id, reason, status", "상품/사용자 신고와 처리 상태 관리"],
                ["transfer", "sender_id, receiver_id, amount, created_at", "포인트 송금 내역 관리"],
                ["private_message", "sender_id, receiver_id, content, created_at", "1:1 채팅 내역 저장"],
            ],
            [33 * mm, 67 * mm, 70 * mm],
        )
    )

    story.append(p("4. 구현 내용", "KH1"))
    sections = [
        ("회원 기능", "회원가입 시 계정명은 3-20자의 영문, 숫자, 밑줄만 허용한다. 비밀번호는 8자 이상 72바이트 이하로 제한하고 bcrypt 해시로 저장한다. 로그인 실패 메시지는 계정 존재 여부가 노출되지 않도록 동일하게 처리하며, 5회 실패 시 300초 동안 잠금 처리한다."),
        ("상품 기능", "로그인 사용자는 상품명, 설명, 가격, 선택 이미지로 상품을 등록할 수 있다. 상품 수정은 판매자 본인만 가능하고, 삭제는 판매자 또는 관리자만 가능하다. 차단된 상품은 일반 사용자에게 노출되지 않는다."),
        ("검색 기능", "상품명 부분 검색을 제공한다. SQL 질의는 파라미터 바인딩을 사용하며, LIKE 메타문자를 이스케이프하여 검색어가 와일드카드로 해석되는 것을 방지했다."),
        ("채팅 기능", "전체 채팅은 SocketIO 브로드캐스트 방식으로 구현했고, 1:1 채팅은 두 사용자 ID를 정렬하여 만든 room을 사용한다. 발신자 정보는 클라이언트가 아니라 서버 세션에서 조회한다."),
        ("신고와 자동 제재", "신고 사유는 필수이며 자기 자신 신고와 중복 신고는 차단된다. 기각되지 않은 신고가 3회 누적되면 상품은 자동 차단되고 사용자는 휴면 상태로 전환된다."),
        ("송금 기능", "송금은 BEGIN IMMEDIATE 트랜잭션과 조건부 UPDATE를 사용하여 잔액 부족과 동시성 문제를 방어했다. 자기 자신 송금, 음수, 문자열, 잔액 초과 금액은 거부한다."),
        ("관리자 기능", "관리자 계정은 서버 초기화 과정에서만 생성된다. 관리자 페이지는 admin_required 데코레이터로 보호되며 사용자, 상품, 신고 상태를 관리한다."),
    ]
    for title, body in sections:
        story.append(p(title, "KH2"))
        story.append(p(body, "KBody"))

    story.append(p("5. 개발 과정에서 확인한 보안 약점과 변경 내용", "KH1"))
    story.append(
        table(
            [
                ["확인한 약점", "위험", "변경 내용"],
                ["약한 비밀번호 저장", "DB 유출 시 계정 탈취", "bcrypt 해시 저장"],
                ["하드코딩된 비밀값", "세션 위조/관리자 탈취", "SECRET_KEY와 ADMIN_PASSWORD 환경변수화"],
                ["SQL 문자열 조합", "SQL Injection", "모든 질의 파라미터 바인딩"],
                ["LIKE 메타문자 오용", "검색 우회/전체 조회", "검색어 이스케이프"],
                ["XSS 입력 저장", "스크립트 실행", "Jinja2 autoescape와 textContent 렌더링"],
                ["CSRF 보호 부재", "의도 없는 상태 변경", "CSRFProtect 전역 적용"],
                ["IDOR", "타인 리소스 조작", "소유자/관리자/대화 당사자 검증"],
                ["위험한 파일 업로드", "웹셸/경로 조작/용량 공격", "확장자 화이트리스트, UUID 파일명, 2MB 제한"],
                ["무차별 대입", "비밀번호 추측", "5회 실패 후 300초 잠금"],
                ["세션 고정", "공격자 세션으로 로그인", "로그인 성공 시 session.clear()"],
                ["송금 경쟁 조건", "잔액 음수/중복 차감", "즉시 트랜잭션과 조건부 차감"],
                ["오류 정보 노출", "구현 정보 노출", "커스텀 에러 페이지와 debug 기본 off"],
            ],
            [45 * mm, 47 * mm, 78 * mm],
        )
    )

    story.append(p("6. 체크리스트 및 테스팅", "KH1"))
    story.append(p("자동 스모크 테스트 파일 smoke_test.py를 작성하여 핵심 기능과 보안 통제를 검증했다. 2026-07-24 실행 결과 총 31건 중 31건이 통과했다.", "KBody"))
    story.append(
        table(
            [
                ["테스트 항목", "결과"],
                ["CSRF 토큰 없는 POST 거부", "PASS"],
                ["회원가입, 중복 계정, 잘못된 계정명, 짧은 비밀번호 검증", "PASS"],
                ["비밀번호 bcrypt 해시 저장", "PASS"],
                ["미로그인 접근 차단, 로그인 성공/실패 처리", "PASS"],
                ["로그인 5회 실패 후 잠금", "PASS"],
                ["상품 등록, 음수/문자열 가격 거부", "PASS"],
                ["타인 상품 수정/삭제 차단", "PASS"],
                ["검색 기능 및 LIKE 메타문자 이스케이프", "PASS"],
                ["저장형 XSS 이스케이프 확인", "PASS"],
                ["송금 성공, 잔액 초과/자기 자신/음수 송금 거부", "PASS"],
                ["신고 3회 누적 시 상품 자동 차단", "PASS"],
                ["차단 상품 일반 사용자 접근 차단", "PASS"],
                ["중복 신고 차단", "PASS"],
                ["일반 사용자 관리자 페이지 접근 차단", "PASS"],
                ["관리자 로그인과 휴면 처리", "PASS"],
                ["휴면 사용자 세션 즉시 차단", "PASS"],
                ["회원가입 role 주입 무시", "PASS"],
            ],
            [130 * mm, 40 * mm],
        )
    )
    story.append(p("테스트 실행 명령: python smoke_test.py", "KCode"))

    story.append(p("7. 유지보수 계획", "KH1"))
    story += bullets(
        [
            "운영 환경에서는 SECRET_KEY와 ADMIN_PASSWORD를 반드시 환경변수로 설정한다.",
            "업로드 파일은 실제 MIME 검증과 이미지 리사이징을 추가해 더 강화할 수 있다.",
            "로그인 실패 횟수 저장소는 배포 환경에서 Redis 같은 중앙 저장소로 이전한다.",
            "SocketIO 운영 배포 시 HTTPS, secure cookie, CORS 제한을 적용한다.",
            "신고 정책은 실제 서비스에서 관리자 검토와 이의 제기 절차를 추가한다.",
            "SQLite는 과제 규모에는 적합하지만 운영 환경에서는 PostgreSQL 등 서버형 DB로 이전한다.",
        ]
    )

    story.append(p("8. AI 도구 활용", "KH1"))
    story.append(p("개발 과정에서 AI 도구를 적극적으로 활용하여 요구사항을 기능 단위로 분해하고, 보안 약점 목록을 도출했으며, 구현 후 테스트 케이스를 확장했다. SQL Injection, XSS, CSRF, IDOR, 파일 업로드, 송금 트랜잭션, 세션 보안 관점의 리뷰 내용을 코드와 테스트에 반영했다.", "KBody"))

    story.append(p("9. 실행 방법 요약", "KH1"))
    story.append(
        p(
            "git clone https://github.com/busandangam/secure-market.git\ncd secure-market\nconda env create -f enviroments.yaml\nconda activate secure_coding\nexport SECRET_KEY=$(python -c \"import secrets; print(secrets.token_hex(32))\")\nexport ADMIN_PASSWORD='원하는_관리자_비밀번호'\npython app.py",
            "KCode",
        )
    )
    story.append(p("서버 주소는 http://localhost:5000 이다. 자세한 환경 설정과 실행 방법은 README.md에 정리했다.", "KBody"))

    story.append(p("10. 결론", "KH1"))
    story.append(p("본 프로젝트는 중고거래 플랫폼의 최소 기능을 구현하는 것에 그치지 않고, 사용자 입력 검증, 인증/인가, CSRF, SQL Injection, XSS, 파일 업로드, 세션, 송금 트랜잭션 등 주요 웹 보안 약점을 함께 점검하고 개선했다. 자동 테스트 31건이 모두 통과하여 핵심 기능과 주요 보안 통제가 정상 동작함을 확인했다.", "KBody"))
    return story


def main():
    doc = BaseDocTemplate(
        str(OUT_PDF),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title="Tiny Second-hand Shopping Platform 개발 보고서",
        author="secure-market",
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")
    doc.addPageTemplates([PageTemplate(id="report", frames=[frame], onPage=header_footer)])
    doc.build(build_story())
    print(OUT_PDF)


if __name__ == "__main__":
    main()
