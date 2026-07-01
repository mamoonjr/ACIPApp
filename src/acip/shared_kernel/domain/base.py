"""Base entity and value object abstractions for DDD aggregates."""

from abc import ABC
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4


@dataclass
class DomainEvent:
    """Base class for domain events published within the modular monolith."""

    event_id: UUID = field(default_factory=uuid4)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    tenant_id: int = 1

    def to_dict(self) -> dict[str, Any]:
        """Serialize event metadata for messaging adapters."""
        return {
            "event_id": str(self.event_id),
            "occurred_at": self.occurred_at.isoformat(),
            "tenant_id": self.tenant_id,
            "event_type": self.__class__.__name__,
        }


class Entity(ABC):
    """Base entity with identity equality semantics."""

    def __init__(self, entity_id: int | None = None) -> None:
        self._id = entity_id

    @property
    def id(self) -> int | None:
        """Return the entity surrogate identifier."""
        return self._id

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Entity):
            return NotImplemented
        return self._id is not None and self._id == other._id

    def __hash__(self) -> int:
        return hash(self._id)


@dataclass(frozen=True)
class ValueObject:
    """Marker base for immutable value objects."""

    def __post_init__(self) -> None:
        """Validate value object invariants in subclasses."""
        self._validate()

    def _validate(self) -> None:
        """Override to enforce value object rules."""


@dataclass(frozen=True)
class ConfidenceScore(ValueObject):
    """AI confidence score constrained to the interval [0, 1]."""

    value: float

    def _validate(self) -> None:
        if not 0.0 <= self.value <= 1.0:
            raise ValueError(f"ConfidenceScore must be between 0 and 1, got {self.value}")


@dataclass(frozen=True)
class AnalyticalInference(ValueObject):
    """Wrapper ensuring AI outputs are never presented as confirmed fact."""

    inference_type: str
    value: str
    confidence_score: ConfidenceScore
    explanation: str
    supporting_evidence: tuple[str, ...]
    disclaimer: str = "Analytical inference — not confirmed fact"

    def _validate(self) -> None:
        if not self.inference_type.strip():
            raise ValueError("inference_type must not be empty")
        if not self.explanation.strip():
            raise ValueError("explanation must not be empty")
