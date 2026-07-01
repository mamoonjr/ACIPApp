"""Seed demo risk indicators and community statistics for the investigation UI.

Run inside the API container:
    python scripts/seed_risk_communities_demo.py
"""

from __future__ import annotations

import argparse
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError

from acip.config.settings import get_settings
from acip.modules.etl.infrastructure.normalization.phone_normalization_service import (
    PhoneNormalizationService,
)
from acip.shared_kernel.infrastructure.database.models.ai import INFERENCE_DISCLAIMER, RiskIndicatorModel
from acip.shared_kernel.infrastructure.database.models.phone import PhoneModel
from acip.shared_kernel.infrastructure.database.models.relationship import (
    CommunityStatisticsModel,
    RiskStatisticsModel,
)
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel
from acip.shared_kernel.infrastructure.database.session import create_db_engine, create_session_factory

TENANT_ID = 1
SOURCE_TAG = "risk-communities-demo"
DEFAULT_REGION = "JO"

COMMUNITIES: list[dict[str, object]] = [
    {
        "id": "1",
        "members": 4,
        "edges": 28,
        "density": Decimal("0.620000"),
        "algorithm": "louvain-demo",
    },
    {
        "id": "2",
        "members": 3,
        "edges": 14,
        "density": Decimal("0.480000"),
        "algorithm": "louvain-demo",
    },
    {
        "id": "3",
        "members": 3,
        "edges": 9,
        "density": Decimal("0.350000"),
        "algorithm": "louvain-demo",
    },
]

# phone E.164 (no +) -> list of risk indicator specs
RISK_SPECS: dict[str, list[dict[str, object]]] = {
    "962796805703": [
        {
            "indicator_type": "financial_request",
            "severity": "HIGH",
            "risk_score": Decimal("0.820000"),
            "confidence_score": Decimal("0.8000"),
            "explanation": "تكرار رسائل تحويل مالي (دينار) مع نفس الأطراف خلال أسبوع واحد.",
        },
        {
            "indicator_type": "urgency_pressure",
            "severity": "MEDIUM",
            "risk_score": Decimal("0.650000"),
            "confidence_score": Decimal("0.7500"),
            "explanation": "لغة ضغط واستعجال في عدة رسائل موجهة من المحور.",
        },
    ],
    "962795555555": [
        {
            "indicator_type": "financial_request",
            "severity": "CRITICAL",
            "risk_score": Decimal("0.910000"),
            "confidence_score": Decimal("0.8500"),
            "explanation": "رسائل بنكية متكررة تتضمن تحويلات ومبالغ مالية حساسة.",
        },
    ],
    "962791111111": [
        {
            "indicator_type": "urgency_pressure",
            "severity": "HIGH",
            "risk_score": Decimal("0.780000"),
            "confidence_score": Decimal("0.7800"),
            "explanation": "طلبات اجتماع عاجل متكررة مع المحور خلال فترة قصيرة.",
        },
    ],
    "962798888888": [
        {
            "indicator_type": "suspicious_link",
            "severity": "MEDIUM",
            "risk_score": Decimal("0.580000"),
            "confidence_score": Decimal("0.7000"),
            "explanation": "نمط اتصال ضعيف مع قفزات مفاجئة في النشاط — يستحق المتابعة.",
        },
    ],
    "962799999999": [
        {
            "indicator_type": "threat_language",
            "severity": "CRITICAL",
            "risk_score": Decimal("0.950000"),
            "confidence_score": Decimal("0.8800"),
            "explanation": "محتوى يشير إلى تهديد/ابتزاز في سياق رسائل جسر بين مجتمعات مختلفة.",
        },
    ],
    "962793333333": [
        {
            "indicator_type": "financial_request",
            "severity": "HIGH",
            "risk_score": Decimal("0.740000"),
            "confidence_score": Decimal("0.7700"),
            "explanation": "تبادل رسائل أعمال مالية مع طلب تقارير ودفعات مستحقة.",
        },
    ],
    "962797777777": [
        {
            "indicator_type": "urgency_pressure",
            "severity": "MEDIUM",
            "risk_score": Decimal("0.610000"),
            "confidence_score": Decimal("0.7200"),
            "explanation": "تذكيرات مواعيد عيادة متكررة مع نبرة استعجال.",
        },
    ],
}


def _resolve_phone_id(session, normalizer: PhoneNormalizationService, raw: str) -> int | None:
    parsed = normalizer.normalize(raw, DEFAULT_REGION)
    if parsed is None:
        return None
    phone_id = session.scalar(
        select(PhoneModel.phone_id).where(
            PhoneModel.tenant_id == TENANT_ID,
            PhoneModel.international_format == parsed.international_format,
        )
    )
    return int(phone_id) if phone_id is not None else None


def _table_exists(session, table: str) -> bool:
    try:
        with session.begin_nested():
            session.execute(text(f"SELECT TOP 0 1 FROM {table}"))
        return True
    except ProgrammingError:
        return False


def seed_risk_communities_demo(*, replace: bool = False) -> None:
    settings = get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    session = session_factory()
    normalizer = PhoneNormalizationService()

    try:
        if replace:
            session.query(RiskIndicatorModel).filter(
                RiskIndicatorModel.tenant_id == TENANT_ID,
                RiskIndicatorModel.model_version == SOURCE_TAG,
            ).delete(synchronize_session=False)

        risk_rows = 0
        if _table_exists(session, "RiskIndicators"):
            for number, specs in RISK_SPECS.items():
                phone_id = _resolve_phone_id(session, normalizer, number)
                if phone_id is None:
                    print(f"  skip risk — phone not found: {number}")
                    continue

                sms_id = session.scalar(
                    select(SmsModel.sms_id)
                    .where(
                        SmsModel.tenant_id == TENANT_ID,
                        (SmsModel.sender_phone_id == phone_id) | (SmsModel.recipient_phone_id == phone_id),
                    )
                    .order_by(SmsModel.sent_date_time.desc())
                    .limit(1)
                )

                for spec in specs:
                    existing = session.scalar(
                        select(RiskIndicatorModel.risk_indicator_id).where(
                            RiskIndicatorModel.tenant_id == TENANT_ID,
                            RiskIndicatorModel.source_type == "PHONE",
                            RiskIndicatorModel.source_id == phone_id,
                            RiskIndicatorModel.indicator_type == spec["indicator_type"],
                            RiskIndicatorModel.model_version == SOURCE_TAG,
                        )
                    )
                    if existing and not replace:
                        continue

                    session.add(
                        RiskIndicatorModel(
                            tenant_id=TENANT_ID,
                            source_type="PHONE",
                            source_id=phone_id,
                            indicator_type=str(spec["indicator_type"]),
                            risk_score=Decimal(str(spec["risk_score"])),
                            severity=str(spec["severity"]),
                            confidence_score=Decimal(str(spec["confidence_score"])),
                            explanation=str(spec["explanation"]),
                            supporting_evidence=f"demo:{number}",
                            inference_disclaimer=INFERENCE_DISCLAIMER,
                            model_version=SOURCE_TAG,
                        )
                    )
                    risk_rows += 1

                    if sms_id is not None:
                        session.add(
                            RiskIndicatorModel(
                                tenant_id=TENANT_ID,
                                source_type="SMS",
                                source_id=int(sms_id),
                                indicator_type=str(spec["indicator_type"]),
                                risk_score=Decimal(str(spec["risk_score"])),
                                severity=str(spec["severity"]),
                                confidence_score=Decimal(str(spec["confidence_score"])),
                                explanation=str(spec["explanation"]),
                                supporting_evidence=f"sms:{sms_id}",
                                inference_disclaimer=INFERENCE_DISCLAIMER,
                                model_version=SOURCE_TAG,
                            )
                        )
                        risk_rows += 1
        else:
            print("RiskIndicators table not found — skipped risk seed.")

        community_rows = 0
        if _table_exists(session, "CommunityStatistics"):
            for comm in COMMUNITIES:
                cid = str(comm["id"])
                existing = session.scalar(
                    select(CommunityStatisticsModel.statistic_id).where(
                        CommunityStatisticsModel.tenant_id == TENANT_ID,
                        CommunityStatisticsModel.community_id == cid,
                        CommunityStatisticsModel.algorithm == "louvain-demo",
                    )
                )
                if existing and not replace:
                    row = session.get(CommunityStatisticsModel, existing)
                    if row:
                        row.member_count = int(comm["members"])
                        row.internal_edge_count = int(comm["edges"])
                        row.density = Decimal(str(comm["density"]))
                    community_rows += 1
                    continue

                session.add(
                    CommunityStatisticsModel(
                        tenant_id=TENANT_ID,
                        community_id=cid,
                        member_count=int(comm["members"]),
                        internal_edge_count=int(comm["edges"]),
                        density=Decimal(str(comm["density"])),
                        algorithm="louvain-demo",
                    )
                )
                community_rows += 1
        else:
            print("CommunityStatistics table not found — communities UI uses SQL influencer fallback.")

        stats_rows = 0
        if _table_exists(session, "RiskStatistics"):
            period_end = date.today()
            period_start = period_end - timedelta(days=30)
            top_risk_phones = [
                ("962795555555", Decimal("0.910000"), 2),
                ("962799999999", Decimal("0.950000"), 1),
                ("962796805703", Decimal("0.820000"), 2),
            ]
            for number, score, anomaly_count in top_risk_phones:
                phone_id = _resolve_phone_id(session, normalizer, number)
                if phone_id is None:
                    continue
                existing = session.scalar(
                    select(RiskStatisticsModel.statistic_id).where(
                        RiskStatisticsModel.tenant_id == TENANT_ID,
                        RiskStatisticsModel.phone_id == phone_id,
                    )
                )
                if existing:
                    row = session.get(RiskStatisticsModel, existing)
                    if row:
                        row.risk_score = score
                        row.anomaly_count = anomaly_count
                        row.high_risk_indicator_count = anomaly_count
                        row.period_start = period_start
                        row.period_end = period_end
                    stats_rows += 1
                    continue

                session.add(
                    RiskStatisticsModel(
                        tenant_id=TENANT_ID,
                        phone_id=phone_id,
                        relationship_id=None,
                        risk_score=score,
                        anomaly_count=anomaly_count,
                        high_risk_indicator_count=anomaly_count,
                        period_start=period_start,
                        period_end=period_end,
                    )
                )
                stats_rows += 1
        else:
            print("RiskStatistics table not found — skipped aggregate risk stats.")

        session.commit()
        print(f"Risk & communities demo seeded: {risk_rows} risk indicators, {community_rows} communities, {stats_rows} risk stats")
        print("\nTry in UI:")
        print("  /risk      — مؤشرات المخاطر")
        print("  /communities — 3 مجتمعات (1=عائلة، 2=أعمال، 3=طبي/خارجي)")
        print("  Hub phone 962796805703 — HIGH financial + MEDIUM urgency")

    finally:
        session.close()
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed risk indicators and community demo data")
    parser.add_argument("--replace", action="store_true", help="Replace prior demo-tagged risk rows")
    args = parser.parse_args()
    seed_risk_communities_demo(replace=args.replace)


if __name__ == "__main__":
    main()
