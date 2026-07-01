"""SQLite telemetry store for relationship intelligence."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from config import DATA_DIR, SQLITE_PATH

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    phone_number TEXT NOT NULL UNIQUE,
    display_name TEXT
);

CREATE TABLE IF NOT EXISTS relationships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_phone TEXT NOT NULL,
    calls_count INTEGER NOT NULL DEFAULT 0,
    sms_count INTEGER NOT NULL DEFAULT 0,
    strength REAL NOT NULL DEFAULT 0.0,
    last_contact_at TEXT NOT NULL,
    role_hint TEXT,
    FOREIGN KEY (contact_phone) REFERENCES contacts(phone_number)
);

CREATE TABLE IF NOT EXISTS pending_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS message_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    qdrant_point_id TEXT,
    sender_phone TEXT NOT NULL,
    recipient_phone TEXT,
    message_body TEXT NOT NULL,
    sent_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS communities (
    community_id TEXT PRIMARY KEY,
    name_ar TEXT NOT NULL,
    detection_reason_ar TEXT NOT NULL,
    relationship_basis_ar TEXT NOT NULL,
    context_type TEXT NOT NULL,
    member_count INTEGER NOT NULL,
    cohesion_score REAL NOT NULL,
    hub_phone TEXT NOT NULL,
    hub_display_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS community_members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    community_id TEXT NOT NULL,
    phone_number TEXT NOT NULL,
    display_name TEXT NOT NULL,
    role_in_community TEXT NOT NULL,
    link_strength REAL NOT NULL,
    link_to_hub TEXT NOT NULL,
    FOREIGN KEY (community_id) REFERENCES communities(community_id),
    UNIQUE (community_id, phone_number)
);

CREATE TABLE IF NOT EXISTS community_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_community_id TEXT NOT NULL,
    target_community_id TEXT NOT NULL,
    link_type_ar TEXT NOT NULL,
    description_ar TEXT NOT NULL,
    bridge_phone TEXT,
    FOREIGN KEY (source_community_id) REFERENCES communities(community_id),
    FOREIGN KEY (target_community_id) REFERENCES communities(community_id)
);
"""

SEED_CONTACTS: list[tuple[str, str | None]] = [
    ("+962791111111", "العقدة المركزية — عمليات مالية"),
    ("+962799876543", "محاسبة فرعية"),
    ("+962781234567", "تنسيق إداري"),
    ("+962772345678", "متابعة ميزانية"),
    ("+962763456789", "حسابات دائنة"),
    ("+962754567890", "تدقيق داخلي"),
    ("+962745678901", "خزينة"),
    ("+962736789012", "مراجعة ربع سنوي"),
    ("+962727890123", "دعم تشغيلي"),
]

SEED_RELATIONSHIPS: list[tuple[str, int, int, float, str, str | None]] = [
    ("+962791111111", 14, 10, 0.76, "2026-06-30T16:45:00", "CFO / Central Node"),
    ("+962799876543", 8, 7, 0.68, "2026-06-29T11:20:00", "Finance Ops"),
    ("+962781234567", 6, 6, 0.61, "2026-06-28T09:10:00", "Admin Coordinator"),
    ("+962772345678", 5, 5, 0.58, "2026-06-27T14:30:00", "Budget Control"),
    ("+962763456789", 4, 4, 0.52, "2026-06-26T10:05:00", "Accounts Payable"),
    ("+962754567890", 3, 3, 0.47, "2026-06-25T08:40:00", "Internal Audit"),
    ("+962745678901", 2, 2, 0.41, "2026-06-24T13:15:00", "Treasury"),
    ("+962736789012", 2, 1, 0.39, "2026-06-23T17:50:00", "Quarter Review"),
    ("+962727890123", 1, 1, 0.33, "2026-06-22T12:00:00", "Operations Support"),
]

SEED_MESSAGES: list[tuple[str | None, str, str | None, str, str]] = [
    (None, "+962791111111", "+962799876543", "تأكيد إقفال الربع الثاني — راجع الحسابات قبل 30 يونيو", "2026-06-30T08:00:00"),
    (None, "+962799876543", "+962791111111", "تأكيد إقفال الربع الثاني — راجع الحسابات قبل 30 يونيو", "2026-06-30T08:05:00"),
    (None, "+962791111111", "+962781234567", "متابعة إقفال الربع الثاني: أرسل تقرير الحسابات قبل نهاية يونيو", "2026-06-29T10:00:00"),
    (None, "+962781234567", "+962791111111", "متابعة إقفال الربع الثاني: أرسل تقرير الحسابات قبل نهاية يونيو", "2026-06-29T10:12:00"),
    (None, "+962772345678", "+962791111111", "حوالة ميزانية الربع الثاني بانتظار الموافقة النهائية", "2026-06-28T15:30:00"),
    (None, "+962763456789", "+962791111111", "فاتورة المورد رقم 4421 — سداد قبل إقفال الحسابات", "2026-06-27T09:45:00"),
    (None, "+962754567890", "+962791111111", "تدقيق دفعات الربع الثاني — جدولة مراجعة عاجلة", "2026-06-26T11:00:00"),
    (None, "+962745678901", "+962791111111", "تحويل خزينة لإقفال الربع — المبلغ 12500 دينار", "2026-06-25T16:20:00"),
    (None, "+962736789012", "+962791111111", "مراجعة ربع سنوي Q2 — تجميع التقارير المالية", "2026-06-24T13:40:00"),
    (None, "+962727890123", "+962791111111", "تنسيق اجتماع إداري لإقفال الربع الثاني", "2026-06-22T12:30:00"),
]

COMMUNITY_DEFINITIONS: list[dict[str, object]] = [
    {
        "community_id": "C_FIN_Q2",
        "name_ar": "مجتمع إقفال مالي Q2",
        "detection_reason_ar": (
            "تجمّع دلالي عالٍ حول رسائل «إقفال الربع الثاني» و«تقرير الحسابات» "
            "مع تكرار زمني بين 22–30 يونيو 2026."
        ),
        "relationship_basis_ar": (
            "علاقات مركزية-شعاعية مع العقدة +962791111111؛ "
            "تفاعل مكثف (مكالمات + SMS) وقوة علاقة ≥ 0.58."
        ),
        "context_type": "finance",
        "member_count": 14,
        "cohesion_score": 0.84,
        "hub_phone": "+962791111111",
        "hub_display_name": "العقدة المركزية — عمليات مالية",
        "roles": [
            "قائد إقفال مالي",
            "محاسب أول",
            "مراقب ميزانية",
            "منسق تقارير",
            "محلل حسابات",
            "مسؤول مدفوعات",
            "مراجع داخلي",
            "كاتب إدخال",
            "مدقق فرعي",
            "منسق خزينة",
            "دعم تشغيل مالي",
            "متابعة فواتير",
            "تنسيق بنكي",
            "أرشفة مستندات",
        ],
    },
    {
        "community_id": "C_ADMIN",
        "name_ar": "مجتمع التنسيق الإداري",
        "detection_reason_ar": (
            "رسائل اجتماعات إدارية وتنسيق مواعيد إقفال الربع "
            "بنمط متابعة مبرمج وليس محادثات عشوائية."
        ),
        "relationship_basis_ar": (
            "شبكة تنسيق أفقية حول +962781234567 مع جسور إلى المجتمع المالي "
            "عبر تبادل تقارير ومواعيد نهائية."
        ),
        "context_type": "business",
        "member_count": 11,
        "cohesion_score": 0.71,
        "hub_phone": "+962781234567",
        "hub_display_name": "تنسيق إداري",
        "roles": [
            "منسق إداري رئيسي",
            "سكرتارية تنفيذية",
            "متابعة اجتماعات",
            "تنسيق موارد",
            "دعم مكاتب",
            "إدارة مواعيد",
            "اتصالات داخلية",
            "مستندات إدارية",
            "تنسيق فرق",
            "متابعة مهام",
            "قناة تصعيد",
        ],
    },
    {
        "community_id": "C_AUDIT",
        "name_ar": "مجتمع المراجعة والتدقيق",
        "detection_reason_ar": (
            "تشابه دلالي في رسائل «تدقيق» و«مراجعة ربع سنوي» "
            "مع قنوات اتصال منفصلة عن التشغيل اليومي."
        ),
        "relationship_basis_ar": (
            "روابط مراجعة مستقلة حول +962754567890؛ "
            "علاقات ضعيفة-متوسطة مع بقية الشبكة لكن متسقة داخل المجتمع."
        ),
        "context_type": "business",
        "member_count": 9,
        "cohesion_score": 0.67,
        "hub_phone": "+962754567890",
        "hub_display_name": "تدقيق داخلي",
        "roles": [
            "مدقق رئيسي",
            "مراجع قانوني",
            "مطابقة دفعات",
            "تدقيق عقود",
            "مراقبة مخاطر",
            "تقارير امتثال",
            "تدقيق فرعي",
            "متابعة استثناءات",
            "أرشفة تدقيق",
        ],
    },
    {
        "community_id": "C_TREASURY",
        "name_ar": "مجتمع الخزينة والمدفوعات",
        "detection_reason_ar": (
            "تجمّع حول تحويلات الخزينة والحوالات والسداد "
            "قبل إقفال الحسابات."
        ),
        "relationship_basis_ar": (
            "قناة مدفوعات مركّزة على +962745678901 مع تبعية مباشرة "
            "للمجتمع المالي عبر موافقات تحويل."
        ),
        "context_type": "finance",
        "member_count": 7,
        "cohesion_score": 0.73,
        "hub_phone": "+962745678901",
        "hub_display_name": "خزينة",
        "roles": [
            "مسؤول خزينة",
            "معتمد تحويل",
            "تنفيذ حوالات",
            "مطابقة بنكية",
            "سداد موردين",
            "تسوية يومية",
            "دعم مدفوعات",
        ],
    },
]

COMMUNITY_LINKS: list[tuple[str, str, str, str, str | None]] = [
    (
        "C_FIN_Q2",
        "C_ADMIN",
        "تبعية تشغيلية",
        "المجتمع الإداري يغذي المجتمع المالي بمواعيد وتقارير إقفال الربع.",
        "+962781234567",
    ),
    (
        "C_FIN_Q2",
        "C_TREASURY",
        "موافقات مالية",
        "تحويلات الخزينة تُغلق حلقة الإقفال المالي قبل نهاية يونيو.",
        "+962745678901",
    ),
    (
        "C_AUDIT",
        "C_FIN_Q2",
        "رقابة مستقلة",
        "مجتمع التدقيق يراجع دفعات المجتمع المالي دون مشاركة تشغيلية مباشرة.",
        "+962754567890",
    ),
]


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or SQLITE_PATH
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_database(db_path: Path | None = None, force_seed: bool = False) -> Path:
    path = db_path or SQLITE_PATH
    conn = get_connection(path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
        if force_seed or _is_empty(conn):
            _seed(conn)
            conn.commit()
    finally:
        conn.close()
    return path


def _is_empty(conn: sqlite3.Connection) -> bool:
    row = conn.execute("SELECT COUNT(*) AS c FROM relationships").fetchone()
    community_row = conn.execute("SELECT COUNT(*) AS c FROM communities").fetchone()
    return int(row["c"]) == 0 or int(community_row["c"]) == 0  # type: ignore[index]


def _seed(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM community_links")
    conn.execute("DELETE FROM community_members")
    conn.execute("DELETE FROM communities")
    conn.execute("DELETE FROM message_log")
    conn.execute("DELETE FROM pending_reports")
    conn.execute("DELETE FROM relationships")
    conn.execute("DELETE FROM contacts")

    conn.executemany(
        "INSERT INTO contacts (phone_number, display_name) VALUES (?, ?)",
        SEED_CONTACTS,
    )
    conn.executemany(
        """
        INSERT INTO relationships
            (contact_phone, calls_count, sms_count, strength, last_contact_at, role_hint)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        SEED_RELATIONSHIPS,
    )
    for _ in range(15):
        conn.execute(
            "INSERT INTO pending_reports (report_type, status, created_at) VALUES (?, ?, ?)",
            ("financial_quarter_close", "pending", datetime.now().isoformat(timespec="seconds")),
        )
    conn.executemany(
        """
        INSERT INTO message_log
            (qdrant_point_id, sender_phone, recipient_phone, message_body, sent_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        SEED_MESSAGES,
    )
    _seed_communities(conn)


def _synthetic_phone(community_index: int, member_index: int) -> str:
    return f"+962790{community_index:01d}{member_index:04d}"


def _seed_communities(conn: sqlite3.Connection) -> None:
    synthetic_counter = 1
    for idx, definition in enumerate(COMMUNITY_DEFINITIONS, start=1):
        conn.execute(
            """
            INSERT INTO communities (
                community_id, name_ar, detection_reason_ar, relationship_basis_ar,
                context_type, member_count, cohesion_score, hub_phone, hub_display_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                definition["community_id"],
                definition["name_ar"],
                definition["detection_reason_ar"],
                definition["relationship_basis_ar"],
                definition["context_type"],
                definition["member_count"],
                definition["cohesion_score"],
                definition["hub_phone"],
                definition["hub_display_name"],
            ),
        )
        roles: list[str] = list(definition["roles"])  # type: ignore[arg-type]
        hub_phone = str(definition["hub_phone"])
        hub_name = str(definition["hub_display_name"])
        community_id = str(definition["community_id"])

        conn.execute(
            """
            INSERT INTO community_members
                (community_id, phone_number, display_name, role_in_community, link_strength, link_to_hub)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (community_id, hub_phone, hub_name, roles[0], 1.0, hub_phone),
        )

        for role_index, role in enumerate(roles[1:], start=1):
            phone = _synthetic_phone(idx, synthetic_counter)
            synthetic_counter += 1
            strength = max(0.35, 1.0 - (role_index * 0.05))
            conn.execute(
                """
                INSERT INTO community_members
                    (community_id, phone_number, display_name, role_in_community, link_strength, link_to_hub)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (community_id, phone, f"{role} — {community_id}", role, strength, hub_phone),
            )
            conn.execute(
                "INSERT OR IGNORE INTO contacts (phone_number, display_name) VALUES (?, ?)",
                (phone, f"{role} — {community_id}"),
            )

    conn.executemany(
        """
        INSERT INTO community_links
            (source_community_id, target_community_id, link_type_ar, description_ar, bridge_phone)
        VALUES (?, ?, ?, ?, ?)
        """,
        COMMUNITY_LINKS,
    )


def load_relationships_df(db_path: Path | None = None) -> pd.DataFrame:
    init_database(db_path)
    conn = get_connection(db_path)
    try:
        query = """
        SELECT
            r.contact_phone AS phone_number,
            COALESCE(c.display_name, r.contact_phone) AS display_name,
            r.calls_count,
            r.sms_count,
            (r.calls_count + r.sms_count) AS total_interactions,
            r.strength AS relationship_strength,
            r.last_contact_at,
            r.role_hint
        FROM relationships r
        LEFT JOIN contacts c ON c.phone_number = r.contact_phone
        ORDER BY total_interactions DESC, relationship_strength DESC
        """
        return pd.read_sql_query(query, conn)
    finally:
        conn.close()


def load_dashboard_kpis(db_path: Path | None = None) -> dict[str, Any]:
    init_database(db_path)
    conn = get_connection(db_path)
    try:
        totals = conn.execute(
            """
            SELECT
                COALESCE(SUM(calls_count + sms_count), 0) AS total_interactions,
                COUNT(*) AS active_contacts
            FROM relationships
            """
        ).fetchone()
        pending = conn.execute(
            "SELECT COUNT(*) AS c FROM pending_reports WHERE status = 'pending'"
        ).fetchone()
        return {
            "total_interactions": int(totals["total_interactions"]),  # type: ignore[index]
            "active_contacts": int(totals["active_contacts"]),  # type: ignore[index]
            "pending_financial_reports": int(pending["c"]),  # type: ignore[index]
        }
    finally:
        conn.close()


def load_community_snapshot(db_path: Path | None = None):
    from communities import build_snapshot_from_rows

    init_database(db_path)
    conn = get_connection(db_path)
    try:
        community_rows = [
            dict(row)
            for row in conn.execute(
                """
                SELECT community_id, name_ar, detection_reason_ar, relationship_basis_ar,
                       context_type, member_count, cohesion_score, hub_phone, hub_display_name
                FROM communities
                ORDER BY cohesion_score DESC
                """
            ).fetchall()
        ]
        member_rows = [
            dict(row)
            for row in conn.execute(
                """
                SELECT community_id, phone_number, display_name, role_in_community,
                       link_strength, link_to_hub
                FROM community_members
                ORDER BY community_id, link_strength DESC
                """
            ).fetchall()
        ]
        link_rows = [
            dict(row)
            for row in conn.execute(
                """
                SELECT source_community_id, target_community_id, link_type_ar,
                       description_ar, bridge_phone
                FROM community_links
                """
            ).fetchall()
        ]
        return build_snapshot_from_rows(community_rows, member_rows, link_rows)
    finally:
        conn.close()


def load_message_log_df(db_path: Path | None = None) -> pd.DataFrame:
    init_database(db_path)
    conn = get_connection(db_path)
    try:
        return pd.read_sql_query(
            """
            SELECT id, qdrant_point_id, sender_phone, recipient_phone,
                   message_body, sent_at
            FROM message_log
            ORDER BY sent_at DESC
            """,
            conn,
        )
    finally:
        conn.close()
