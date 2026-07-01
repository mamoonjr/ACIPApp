"""Copilot retrieval ports."""

from abc import ABC, abstractmethod

from acip.modules.copilot.application.dtos.copilot_dtos import (
    ClassifiedQuestion,
    CopilotAskRequest,
    EvidenceRecord,
)


class ISqlKnowledgeRetriever(ABC):
    @abstractmethod
    async def retrieve(self, request: CopilotAskRequest, classified: ClassifiedQuestion) -> list[EvidenceRecord]:
        ...


class INeo4jKnowledgeRetriever(ABC):
    @abstractmethod
    def retrieve(self, request: CopilotAskRequest, classified: ClassifiedQuestion) -> list[EvidenceRecord]:
        ...


class IQdrantKnowledgeRetriever(ABC):
    @abstractmethod
    def retrieve(self, request: CopilotAskRequest, classified: ClassifiedQuestion) -> list[EvidenceRecord]:
        ...
