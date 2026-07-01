"""Repair corrupted Arabic SMS bodies (VARCHAR insert artifacts).

Run inside the API container:
    python scripts/repair_sms_unicode.py
    python scripts/repair_sms_unicode.py /tmp/sms_sample_arabic.xlsx
"""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import bindparam, select, text

from acip.config.settings import get_settings
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel
from acip.shared_kernel.infrastructure.database.session import create_db_engine, create_session_factory
from acip.shared_kernel.infrastructure.database.types import Nvarchar

TENANT_ID = 1

# Demo seed messages (source_system = demo-seed)
DEMO_SMS = [
    {
        "sender": "962796805703",
        "recipient": "962791234567",
        "body": "مرحبا، كيف حالك؟ هل يمكننا الاجتماع غدا؟",
    },
    {
        "sender": "962796805703",
        "recipient": "962785551234",
        "body": "تم تحويل مبلغ 500 دينار إلى حسابك البنكي",
    },
    {
        "sender": "962791234567",
        "recipient": "962796805703",
        "body": "شكراً لك على الخدمة الممتازة",
    },
    {
        "sender": "962796805703",
        "recipient": "962791234567",
        "body": "موعدك في العيادة غدا الساعة 3 مساءً",
    },
    {
        "sender": "962785551234",
        "recipient": "962796805703",
        "body": "تذكير: فاتورة الكهرباء مستحقة الدفع قبل نهاية الشهر",
    },
]


def _read_excel_rows(path: Path) -> list[dict[str, object]]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    sheet = workbook.active
    rows_iter = sheet.iter_rows(values_only=True)
    header = [str(cell).strip() if cell is not None else "" for cell in next(rows_iter)]
    records: list[dict[str, object]] = []
    for values in rows_iter:
        if not any(values):
            continue
        records.append(
            {
                header[index]: values[index]
                for index in range(len(header))
                if header[index]
            }
        )
    workbook.close()
    return records


def _update_body(session, sms_id: int, body: str) -> None:
    session.execute(
        text(
            """
            UPDATE Sms
            SET MessageBody = :body,
                CharacterCount = :chars,
                LanguageCode = COALESCE(LanguageCode, N'ar')
            WHERE SmsId = :sms_id AND TenantId = :tenant_id
            """
        ).bindparams(
            bindparam("body", type_=Nvarchar(None)),
            bindparam("sms_id"),
            bindparam("chars"),
            bindparam("tenant_id"),
        ),
        {
            "body": body,
            "chars": len(body),
            "sms_id": sms_id,
            "tenant_id": TENANT_ID,
        },
    )


def repair_demo_sms(session) -> int:
    count = 0
    for msg in DEMO_SMS:
        row = session.scalar(
            select(SmsModel.sms_id).where(
                SmsModel.tenant_id == TENANT_ID,
                SmsModel.source_system == "demo-seed",
                SmsModel.sender_number == msg["sender"],
                SmsModel.recipient_number == msg["recipient"],
            )
        )
        if row is None:
            continue
        _update_body(session, int(row), msg["body"])
        count += 1
    return count


def repair_excel_sms(session, path: Path) -> int:
    rows = _read_excel_rows(path)
    count = 0
    for index, row in enumerate(rows, start=1):
        body = str(row.get("MessageText", "") or "").strip()
        if not body:
            continue
        external_id = f"sms-xlsx-{index:05d}"
        sms_id = session.scalar(
            select(SmsModel.sms_id).where(
                SmsModel.tenant_id == TENANT_ID,
                SmsModel.external_id == external_id,
            )
        )
        if sms_id is None:
            continue
        _update_body(session, int(sms_id), body)
        count += 1
    return count


def main() -> None:
    settings = get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    session = session_factory()
    try:
        demo_count = repair_demo_sms(session)
        excel_count = 0
        if len(sys.argv) > 1:
            excel_path = Path(sys.argv[1])
            if excel_path.is_file():
                excel_count = repair_excel_sms(session, excel_path)
            else:
                print(f"Excel file not found: {excel_path}")
        session.commit()
        print(f"Repaired {demo_count} demo SMS and {excel_count} Excel SMS with Unicode bodies.")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        engine.dispose()


if __name__ == "__main__":
    main()
