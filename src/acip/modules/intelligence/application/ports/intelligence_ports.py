"""Intelligence module ports."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Sequence

from acip.modules.intelligence.application.dtos.intelligence_dtos import (
    ConversationIntelligence,
    SmsIntelligenceResult,
)


class IEmbeddingStore(ABC):
    """Vector store for SMS embeddings."""

    @abstractmethod
    def ensure_collection(self, dimension: int) -> None:
        ...

    @abstractmethod
    def upsert_sms_embedding(
        self,
        tenant_id: int,
        sms_id: int,
        vector: Sequence[float],
        payload: dict,
    ) -> str:
        ...

    @abstractmethod
    def search(
        self,
        tenant_id: int,
        query_vector: Sequence[float],
        limit: int,
    ) -> list[tuple[int, float, dict]]:
        ...


class IInferenceWriteRepository(ABC):
    """Persist AI inference outputs to SQL."""

    @abstractmethod
    def begin_execution(self, tenant_id: int) -> int:
        ...

    @abstractmethod
    def get_unprocessed_sms_ids(
        self,
        tenant_id: int,
        *,
        sms_ids: list[int] | None = None,
        import_batch_id: int | None = None,
        limit: int = 500,
    ) -> list[tuple[int, str | None, datetime, int, int, str | None]]:
        ...

    @abstractmethod
    def get_conversation_messages(
        self, tenant_id: int, conversation_id: str
    ) -> list[tuple[str | None, str, int, int]]:
        ...

    @abstractmethod
    def get_conversation_phone_pairs(
        self, tenant_id: int, conversation_id: str
    ) -> list[tuple[int, int, int, bool, int]]:
        ...

    @abstractmethod
    def save_sms_intelligence(self, result: SmsIntelligenceResult, execution_id: int) -> None:
        ...

    @abstractmethod
    def save_conversation_intelligence(self, result: ConversationIntelligence, execution_id: int) -> None:
        ...


class IInferenceReadRepository(ABC):
    """Read persisted AI inference outputs."""

    @abstractmethod
    async def get_sms_intelligence(self, tenant_id: int, sms_id: int) -> SmsIntelligenceResult | None:
        ...

    @abstractmethod
    async def get_conversation_intelligence(
        self, tenant_id: int, conversation_id: str
    ) -> ConversationIntelligence | None:
        ...
