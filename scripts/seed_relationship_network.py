"""Seed a synthetic communication network that exercises all relationship features.

Creates ~10 phones in a hub-and-spoke graph with cross-links, Arabic SMS,
CDR activity, and materialized Relationships rows.

Run inside the API container:
    python scripts/seed_relationship_network.py
    python scripts/seed_relationship_network.py --sync-graph
"""

from __future__ import annotations

import argparse
import random
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError

from acip.config.settings import get_settings
from acip.modules.etl.infrastructure.hashing.record_hash_service import RecordHashService
from acip.modules.etl.infrastructure.normalization.phone_normalization_service import (
    PhoneNormalizationService,
)
from acip.shared_kernel.infrastructure.database.models.cdr import CdrModel
from acip.shared_kernel.infrastructure.database.models.phone import PhoneModel
from acip.shared_kernel.infrastructure.database.models.relationship import RelationshipModel
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel
from acip.shared_kernel.infrastructure.database.session import create_db_engine, create_session_factory

TENANT_ID = 1
SOURCE_SYSTEM = "relationship-demo"
DEFAULT_REGION = "JO"

# Hub + inner / outer ring (Jordan mobile numbers)
NETWORK_PHONES: list[dict[str, str]] = [
    {"number": "962796805703", "label": "عماد — المحور"},
    {"number": "962791111111", "label": "أحمد — صديق مقرب"},
    {"number": "962792222222", "label": "سارة — عائلة"},
    {"number": "962793333333", "label": "خالد — أعمال"},
    {"number": "962794444444", "label": "ليلى — زميلة"},
    {"number": "962795555555", "label": "يوسف — بنك"},
    {"number": "962797777777", "label": "نورا — عيادة"},
    {"number": "962798888888", "label": "طارق — ضعيف الارتباط"},
    {"number": "962799999999", "label": "مريم — جسر"},
    {"number": "962790000001", "label": "عميل قديم"},
]

# (phone_a, phone_b, calls, sms) — undirected pairs; hub is 962796805703
NETWORK_EDGES: list[tuple[str, str, int, int]] = [
    ("962796805703", "962791111111", 14, 10),
    ("962796805703", "962792222222", 11, 8),
    ("962796805703", "962793333333", 9, 6),
    ("962796805703", "962794444444", 7, 5),
    ("962796805703", "962795555555", 6, 7),
    ("962796805703", "962797777777", 5, 4),
    ("962796805703", "962798888888", 2, 1),
    ("962796805703", "962799999999", 4, 3),
    ("962796805703", "962790000001", 3, 2),
    ("962791111111", "962792222222", 5, 4),
    ("962792222222", "962793333333", 4, 3),
    ("962793333333", "962794444444", 3, 2),
    ("962794444444", "962795555555", 4, 5),
    ("962795555555", "962797777777", 2, 2),
    ("962798888888", "962799999999", 3, 2),
    ("962799999999", "962790000001", 2, 1),
]

SMS_TEMPLATES: list[str] = [
    "مرحبا، كيف حالك اليوم؟ هل يمكننا الاجتماع غدا؟",
    "تم تحويل مبلغ {amount} دينار إلى حسابك البنكي",
    "شكراً لك على الخدمة الممتازة",
    "موعدك في العيادة غدا الساعة {hour} مساءً",
    "تذكير: فاتورة الكهرباء مستحقة الدفع قبل نهاية الشهر",
    "هل يمكنك إرسال التقرير المالي قبل نهاية الأسبوع؟",
    "العائلة بخير، نتمنى رؤيتك قريباً",
    "تم استلام الدفعة، شكراً لتعاونك",
    "لدينا اجتماع عاجل بخصوص المشروع الجديد",
    "رسالة اختبار للبحث الدلالي عن كلمة مرحبا ودينار",
]


def _pair_key(phone_a_id: int, phone_b_id: int) -> tuple[int, int]:
    return (min(phone_a_id, phone_b_id), max(phone_a_id, phone_b_id))


def _resolve_phone(
    session,
    normalizer: PhoneNormalizationService,
    raw: str,
    *,
    label: str | None = None,
) -> int:
    parsed = normalizer.normalize(raw, DEFAULT_REGION)
    if parsed is None:
        raise ValueError(f"Could not normalize phone number: {raw}")

    e164 = parsed.international_format
    existing = session.scalar(
        select(PhoneModel).where(
            PhoneModel.tenant_id == TENANT_ID,
            PhoneModel.international_format == e164,
        )
    )
    if existing is not None:
        if label:
            existing.label = label
        return int(existing.phone_id)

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
    phone = session.scalar(
        select(PhoneModel).where(
            PhoneModel.tenant_id == TENANT_ID,
            PhoneModel.international_format == e164,
        )
    )
    if phone is None:
        raise RuntimeError(f"Failed to insert phone record for {raw}")
    if label:
        phone.label = label
    return int(phone.phone_id)


def _materialize_relationships(
    session,
    pair_stats: dict[tuple[int, int], dict[str, int | datetime | None]],
) -> int:
    written = 0
    for (phone_a_id, phone_b_id), stats in pair_stats.items():
        total_calls = int(stats["total_calls"])
        total_sms = int(stats["total_sms"])
        if total_calls == 0 and total_sms == 0:
            continue

        strength = min(1.0, (total_calls * 2 + total_sms) / 50.0)
        existing = session.scalar(
            select(RelationshipModel).where(
                RelationshipModel.tenant_id == TENANT_ID,
                RelationshipModel.phone_a_id == phone_a_id,
                RelationshipModel.phone_b_id == phone_b_id,
            )
        )
        if existing:
            existing.total_calls = total_calls
            existing.total_sms = total_sms
            existing.relationship_strength_score = Decimal(str(round(strength, 6)))
            existing.first_contact_at = stats.get("first_contact")
            existing.last_contact_at = stats.get("last_contact")
        else:
            session.add(
                RelationshipModel(
                    tenant_id=TENANT_ID,
                    phone_a_id=phone_a_id,
                    phone_b_id=phone_b_id,
                    total_calls=total_calls,
                    total_sms=total_sms,
                    relationship_strength_score=Decimal(str(round(strength, 6))),
                    first_contact_at=stats.get("first_contact"),
                    last_contact_at=stats.get("last_contact"),
                )
            )
        written += 1
    return written


def repair_network_labels(session) -> int:
    """Re-apply Arabic labels for demo network phones (fixes VARCHAR corruption)."""
    normalizer = PhoneNormalizationService()
    updated = 0
    for entry in NETWORK_PHONES:
        parsed = normalizer.normalize(entry["number"], DEFAULT_REGION)
        if parsed is None:
            continue
        phone = session.scalar(
            select(PhoneModel).where(
                PhoneModel.tenant_id == TENANT_ID,
                PhoneModel.international_format == parsed.international_format,
            )
        )
        if phone is None:
            continue
        phone.label = entry["label"]
        updated += 1
    session.commit()
    return updated


def seed_relationship_network(*, sync_graph: bool = False, labels_only: bool = False) -> None:
    settings = get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    session = session_factory()

    normalizer = PhoneNormalizationService()
    hasher = RecordHashService()
    rng = random.Random(42)

    phone_ids: dict[str, int] = {}
    pair_stats: dict[tuple[int, int], dict[str, int | datetime | None]] = defaultdict(
        lambda: {
            "total_calls": 0,
            "total_sms": 0,
            "first_contact": None,
            "last_contact": None,
        }
    )

    try:
        if labels_only:
            updated = repair_network_labels(session)
            print(f"Repaired {updated} phone labels (Arabic).")
            return

        for entry in NETWORK_PHONES:
            phone_ids[entry["number"]] = _resolve_phone(
                session,
                normalizer,
                entry["number"],
                label=entry["label"],
            )

        base_time = datetime.now(UTC).replace(microsecond=0)
        call_counter = 0
        sms_counter = 0

        for edge_idx, (raw_a, raw_b, call_count, sms_count) in enumerate(NETWORK_EDGES):
            id_a = phone_ids[raw_a]
            id_b = phone_ids[raw_b]
            pair = _pair_key(id_a, id_b)

            for seq in range(call_count):
                call_counter += 1
                outbound = seq % 2 == 0
                caller_raw, receiver_raw = (raw_a, raw_b) if outbound else (raw_b, raw_a)
                caller_id, receiver_id = (id_a, id_b) if outbound else (id_b, id_a)
                start = base_time - timedelta(days=edge_idx, hours=seq * 3, minutes=rng.randint(0, 59))
                duration = rng.randint(30, 600)
                call_id = f"rel-demo-{edge_idx:02d}-{seq:03d}"
                start_iso = start.isoformat()
                record_hash = hasher.hash_cdr(TENANT_ID, SOURCE_SYSTEM, call_id, start_iso)

                if session.query(CdrModel).filter(CdrModel.record_hash == record_hash).first():
                    continue

                session.add(
                    CdrModel(
                        tenant_id=TENANT_ID,
                        call_id=call_id,
                        external_id=call_id,
                        source_system=SOURCE_SYSTEM,
                        caller_number=caller_raw,
                        receiver_number=receiver_raw,
                        caller_phone_id=caller_id,
                        receiver_phone_id=receiver_id,
                        start_time=start,
                        end_time=start + timedelta(seconds=duration),
                        duration_seconds=duration,
                        call_direction="OUTBOUND",
                        record_hash=record_hash,
                    )
                )
                pair_stats[pair]["total_calls"] = int(pair_stats[pair]["total_calls"]) + 1
                _touch_contact(pair_stats[pair], start)

            for seq in range(sms_count):
                sms_counter += 1
                outbound = seq % 2 == 0
                sender_raw, recipient_raw = (raw_a, raw_b) if outbound else (raw_b, raw_a)
                sender_id, recipient_id = (id_a, id_b) if outbound else (id_b, id_a)
                sent = base_time - timedelta(days=edge_idx, hours=seq * 2 + 1, minutes=rng.randint(0, 59))
                template = SMS_TEMPLATES[(edge_idx + seq) % len(SMS_TEMPLATES)]
                body = template.format(amount=rng.randint(50, 2000), hour=rng.randint(1, 11))
                body_hash = hasher.hash_text(body)
                sent_iso = sent.isoformat()
                record_hash = hasher.hash_sms(
                    TENANT_ID,
                    SOURCE_SYSTEM,
                    sender_raw,
                    recipient_raw,
                    sent_iso,
                    body_hash,
                )

                if session.query(SmsModel).filter(SmsModel.record_hash == record_hash).first():
                    continue

                session.add(
                    SmsModel(
                        tenant_id=TENANT_ID,
                        external_id=f"rel-sms-{sms_counter:05d}",
                        conversation_id=f"conv-{pair[0]}-{pair[1]}",
                        source_system=SOURCE_SYSTEM,
                        sender_number=sender_raw,
                        recipient_number=recipient_raw,
                        sender_phone_id=sender_id,
                        recipient_phone_id=recipient_id,
                        message_direction="OUTBOUND",
                        sent_date_time=sent,
                        message_body=body,
                        body_hash=body_hash,
                        character_count=len(body),
                        language_code="ar",
                        record_hash=record_hash,
                    )
                )
                pair_stats[pair]["total_sms"] = int(pair_stats[pair]["total_sms"]) + 1
                _touch_contact(pair_stats[pair], sent)

        relationship_rows = 0
        if _relationships_table_exists(session):
            relationship_rows = _materialize_relationships(session, pair_stats)
        else:
            print("Relationships table not found — using Cdr/Sms SQL fallback in the API.")

        session.commit()

        cdr_n = session.query(CdrModel).filter(CdrModel.source_system == SOURCE_SYSTEM).count()
        sms_n = session.query(SmsModel).filter(SmsModel.source_system == SOURCE_SYSTEM).count()

        print(f"Relationship demo seeded: {cdr_n} CDR, {sms_n} SMS, {relationship_rows} relationship rows")
        print("\nPhone number → ID (hub = عماد):")
        for entry in NETWORK_PHONES:
            pid = phone_ids[entry["number"]]
            print(f"  {entry['number']:14} → ID {pid:3}  ({entry['label']})")

        hub_id = phone_ids["962796805703"]
        print(f"\nTry in UI:")
        print(f"  Profile:  /phones/962796805703  (ID {hub_id})")
        print(f"  Timeline: /timeline?phone=962796805703")
        print(f"  Graph:    /graph?phone=962796805703")
        print(f"  Search:   مرحبا | دينار | فاتورة")

        if sync_graph:
            _enqueue_graph_sync(settings)

    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        engine.dispose()


def _relationships_table_exists(session) -> bool:
    try:
        with session.begin_nested():
            session.execute(text("SELECT TOP 0 RelationshipId FROM Relationships"))
        return True
    except ProgrammingError:
        return False


def _touch_contact(stats: dict[str, int | datetime | None], moment: datetime) -> None:
    first = stats.get("first_contact")
    last = stats.get("last_contact")
    if first is None or moment < first:
        stats["first_contact"] = moment
    if last is None or moment > last:
        stats["last_contact"] = moment


def _enqueue_graph_sync(settings) -> None:
    try:
        from acip.modules.graph.infrastructure.workers.celery_dispatcher import CeleryGraphDispatcher

        task_id = CeleryGraphDispatcher().enqueue(TENANT_ID, run_analytics=True, run_betweenness=False)
        print(f"Graph sync enqueued (task {task_id})")
    except Exception as exc:
        print(f"Graph sync skipped: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed relationship demo network")
    parser.add_argument(
        "--sync-graph",
        action="store_true",
        help="Enqueue Neo4j graph sync after seeding (requires Celery worker)",
    )
    parser.add_argument(
        "--labels-only",
        action="store_true",
        help="Only repair Arabic phone labels (no new CDR/SMS)",
    )
    args = parser.parse_args()
    seed_relationship_network(sync_graph=args.sync_graph, labels_only=args.labels_only)


if __name__ == "__main__":
    main()
