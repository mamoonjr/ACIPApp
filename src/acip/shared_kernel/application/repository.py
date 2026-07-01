"""Repository interface contracts for the Repository Pattern.

Concrete implementations live in module infrastructure layers.
Phase 0 defines only abstract contracts — no persistence logic.
"""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

T = TypeVar("T")
ID = TypeVar("ID", int, str)


class IRepository(ABC, Generic[T, ID]):
    """Generic repository interface for aggregate persistence."""

    @abstractmethod
    def get_by_id(self, entity_id: ID) -> T | None:
        """Retrieve an entity by its identifier."""
        ...

    @abstractmethod
    def add(self, entity: T) -> T:
        """Persist a new entity."""
        ...

    @abstractmethod
    def update(self, entity: T) -> T:
        """Persist changes to an existing entity."""
        ...

    @abstractmethod
    def delete(self, entity_id: ID) -> bool:
        """Remove an entity by identifier. Returns True if deleted."""
        ...


class IReadOnlyRepository(ABC, Generic[T, ID]):
    """Read-only repository for query-side access."""

    @abstractmethod
    def get_by_id(self, entity_id: ID) -> T | None:
        """Retrieve an entity by its identifier."""
        ...
