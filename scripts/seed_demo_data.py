"""Seed demo CDR and SMS records (Arabic SMS, Jordan phone 962796805703).

Run inside the API container:
    python scripts/seed_demo_data.py
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text

from acip.config.settings import get_settings
from acip.modules.etl.infrastructure.hashing.record_hash_service import RecordHashService
from acip.modules.etl.infrastructure.normalization.phone_normalization_service import (
    PhoneNormalizationService,
)
from acip.shared_kernel.infrastructure.database.models.cdr import CdrModel
from acip.shared_kernel.infrastructure.database.models.phone import PhoneModel
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel
from acip.shared_kernel.infrastructure.database.session import create_db_engine, create_session_factory

TENANT_ID = 1
SOURCE_SYSTEM = "demo-seed"
DEFAULT_REGION = "JO"
TARGET_PHONE = "962796805703"

DEMO_PHONES = [
    TARGET_PHONE,
    "962791234567",
    "962785551234",
    "+14155551234",
]

ARABIC_SMS = [
    {
        "sender": TARGET_PHONE,
        "recipient": "962791234567",
        "direction": "OUTBOUND",
        "body": "مرحبا، كيف حالك؟ هل يمكننا الاجتماع غدا؟",
    },
    {
        "sender": TARGET_PHONE,
        "recipient": "962785551234",
        "direction": "OUTBOUND",
        "body": "تم تحويل مبلغ 500 دينار إلى حسابك البنكي",
    },
    {
        "sender": "962791234567",
        "recipient": TARGET_PHONE,
        "direction": "INBOUND",
        "body": "شكراً لك على الخدمة الممتازة",
    },
    {
        "sender": TARGET_PHONE,
        "recipient": "962791234567",
        "direction": "OUTBOUND",
        "body": "موعدك في العيادة غدا الساعة 3 مساءً",
    },
    {
        "sender": "962785551234",
        "recipient": TARGET_PHONE,
        "direction": "INBOUND",
        "body": "تذكير: فاتورة الكهرباء مستحقة الدفع قبل نهاية الشهر",
    },
]

DEMO_CALLS = [
    {
        "call_id": "demo-call-001",
        "caller": TARGET_PHONE,
        "receiver": "962791234567",
        "direction": "OUTBOUND",
        "duration": 120,
        "offset_hours": -48,
    },
    {
        "call_id": "demo-call-002",
        "caller": "962785551234",
        "receiver": TARGET_PHONE,
        "direction": "INBOUND",
        "duration": 45,
        "offset_hours": -36,
    },
    {
        "call_id": "demo-call-003",
        "caller": TARGET_PHONE,
        "receiver": "+14155551234",
        "direction": "OUTBOUND",
        "duration": 300,
        "offset_hours": -24,
    },
    {
        "call_id": "demo-call-004",
        "caller": "962791234567",
        "receiver": TARGET_PHONE,
        "direction": "INBOUND",
        "duration": 90,
        "offset_hours": -12,
    },
    {
        "call_id": "demo-call-005",
        "caller": TARGET_PHONE,
        "receiver": "962785551234",
        "direction": "OUTBOUND",
        "duration": 60,
        "offset_hours": -6,
    },
]


def _resolve_phone(session, normalizer: PhoneNormalizationService, raw: str) -> int:
    """Resolve phone id; insert row with legacy E164 + ORM columns."""
    parsed = normalizer.normalize(raw, DEFAULT_REGION)
    if parsed is None:
        raise ValueError(f"Could not normalize phone number: {raw}")

    e164 = parsed.international_format
    existing = session.scalar(
        select(PhoneModel.phone_id).where(
            PhoneModel.tenant_id == TENANT_ID,
            PhoneModel.international_format == e164,
        )
    )
    if existing is not None:
        return existing

    session.execute(
        text(
            """
            INSERT INTO Phones (
                TenantId, E164, OriginalNumber, NormalizedNumber, InternationalFormat, IsActive
            )
            VALUES (:tenant_id, :e164, :original, :normalized, :e164, 1)
            """
        ),
        {
            "tenant_id": TENANT_ID,
            "e164": e164,
            "original": parsed.original_number,
            "normalized": parsed.normalized_number,
        },
    )
    session.flush()
    phone_id = session.scalar(
        select(PhoneModel.phone_id).where(
            PhoneModel.tenant_id == TENANT_ID,
            PhoneModel.international_format == e164,
        )
    )
    if phone_id is None:
        raise RuntimeError(f"Failed to insert phone record for {raw}")
    return int(phone_id)


def seed_demo_data() -> None:
    settings = get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    session = session_factory()

    normalizer = PhoneNormalizationService()
    hasher = RecordHashService()

    try:
        base_time = datetime.now(UTC).replace(microsecond=0)

        for call in DEMO_CALLS:
            start = base_time + timedelta(hours=call["offset_hours"])
            start_iso = start.isoformat()
            record_hash = hasher.hash_cdr(TENANT_ID, SOURCE_SYSTEM, call["call_id"], start_iso)
            existing = session.query(CdrModel).filter(CdrModel.record_hash == record_hash).first()
            if existing:
                continue

            caller_id = _resolve_phone(session, normalizer, call["caller"])
            receiver_id = _resolve_phone(session, normalizer, call["receiver"])
            end = start + timedelta(seconds=call["duration"])

            session.add(
                CdrModel(
                    tenant_id=TENANT_ID,
                    call_id=call["call_id"],
                    source_system=SOURCE_SYSTEM,
                    caller_number=call["caller"],
                    receiver_number=call["receiver"],
                    caller_phone_id=caller_id,
                    receiver_phone_id=receiver_id,
                    start_time=start,
                    end_time=end,
                    duration_seconds=call["duration"],
                    call_direction=call["direction"],
                    record_hash=record_hash,
                )
            )

        for index, msg in enumerate(ARABIC_SMS):
            sent = base_time + timedelta(hours=-72 + index * 6)
            sent_iso = sent.isoformat()
            body = msg["body"]
            body_hash = hasher.hash_text(body)
            record_hash = hasher.hash_sms(
                TENANT_ID,
                SOURCE_SYSTEM,
                msg["sender"],
                msg["recipient"],
                sent_iso,
                body_hash,
            )
            existing = session.query(SmsModel).filter(SmsModel.record_hash == record_hash).first()
            if existing:
                if existing.message_body != body:
                    existing.message_body = body
                    existing.character_count = len(body)
                    existing.language_code = "ar"
                continue

            sender_id = _resolve_phone(session, normalizer, msg["sender"])
            recipient_id = _resolve_phone(session, normalizer, msg["recipient"])

            session.add(
                SmsModel(
                    tenant_id=TENANT_ID,
                    source_system=SOURCE_SYSTEM,
                    sender_number=msg["sender"],
                    recipient_number=msg["recipient"],
                    sender_phone_id=sender_id,
                    recipient_phone_id=recipient_id,
                    message_direction=msg["direction"],
                    sent_date_time=sent,
                    message_body=body,
                    body_hash=body_hash,
                    character_count=len(body),
                    language_code="ar",
                    record_hash=record_hash,
                )
            )

        session.commit()
        cdr_count = session.query(CdrModel).filter(CdrModel.source_system == SOURCE_SYSTEM).count()
        sms_count = session.query(SmsModel).filter(SmsModel.source_system == SOURCE_SYSTEM).count()
        print(f"Demo data ready: {cdr_count} CDR calls, {sms_count} Arabic SMS (phone {TARGET_PHONE})")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        engine.dispose()


if __name__ == "__main__":
    seed_demo_data()
