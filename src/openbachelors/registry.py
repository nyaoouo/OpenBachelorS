"""The one form of registration: entries of a kind, found by key and called by hook name."""
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Generic, TypeVar


@dataclass(frozen=True, kw_only=True)
class Entry:
    id: str  # unique in its registry, used in logs and overview rows
    keys: tuple[str, ...] = ()  # what it answers to when that is not its id; unique in its registry


T = TypeVar("T", bound=Entry)
_registries = []


class Registry(Generic[T]):
    """The entries of one kind, loaded at first use, so import cycles cannot arise; start-up checks them all."""

    def __init__(self, name: str, entries: Callable[[], Iterable[T]]):
        self.name = name
        self._source = entries
        self._entries = None
        self._by_key = None
        _registries.append(self)

    def _load(self) -> tuple[T, ...]:
        if self._entries is None:
            entries, ids, by_key = tuple(self._source()), set(), {}
            for entry in entries:
                if entry.id in ids:
                    raise RuntimeError(f"{self.name}: duplicate id {entry.id}")
                ids.add(entry.id)
                for key in entry.keys or (entry.id,):
                    if key in by_key:
                        raise RuntimeError(f"{self.name}: duplicate key {key}")
                    by_key[key] = entry
            self._by_key, self._entries = by_key, entries
        return self._entries

    def __iter__(self) -> Iterator[T]:
        """Entries in registration order, which is the call order."""
        return iter(self._load())

    def get(self, key: str) -> T | None:
        self._load()
        return self._by_key.get(key)

    def hooks(self, field: str) -> Iterator[Callable]:
        """That hook of every entry that sets it; an unknown field raises."""
        for entry in self._load():
            hook = getattr(entry, field)
            if hook is not None:
                yield hook


def check_registries() -> None:
    """Load every registry, so that a broken registration stops the start and not the first battle."""
    for registry in _registries:
        registry._load()
