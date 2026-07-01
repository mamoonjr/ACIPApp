"""Async repository interface contracts."""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

T = TypeVar("T")
ID = TypeVar("ID", int, str)


class IAsyncReadOnlyRepository(ABC, Generic[T, ID]):
    """Async read-only repository for query-side access."""

    @abstractmethod
    async def get_by_id(self, tenant_id: int, entity_id: ID) -> T | None:
        """Retrieve an entity scoped to tenant."""
        ...
