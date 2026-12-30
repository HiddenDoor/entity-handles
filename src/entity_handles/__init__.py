"""Let a language model point at your records by readable handle instead of UUID.

>>> handles = EntityHandles(characters)
>>> list(handles)
['@muskat_purplefoot', '@l_oreal_neverstab']
>>> handles.resolve("@muskat_purplefoot")
Character(name='Muskat Purplefoot', ...)
"""

import hashlib
import re
import unicodedata
from collections.abc import Callable, Hashable, Iterable, Iterator, Mapping
from operator import attrgetter
from typing import Generic, TypeVar

__all__ = ["EntityHandles"]

T = TypeVar("T")

_TWIN_HANDLE = re.compile(r"(?P<name>.*)-(?P<suffix>[0-9a-f]{8})\W*", re.DOTALL)


class EntityHandles(Mapping[str, T], Generic[T]):
    """The handles for one prompt: a read-only mapping of handle to entity.

    Entities need a `name` and an `id`. For any other shape, pass functions that fetch them:
    `EntityHandles(rows, name=itemgetter("title"), id=itemgetter("pk"))`.

    Build a new one for each prompt, and store real ids rather than handles.
    """

    def __init__(
        self,
        entities: Iterable[T],
        *,
        name: Callable[[T], str] = attrgetter("name"),
        id: Callable[[T], Hashable] = attrgetter("id"),
    ) -> None:
        """Raises `ValueError` if one id appears under two different names."""
        self._get_id = id
        self._entities: dict[str, T] = {}
        self._handle_by_id: dict[Hashable, str] = {}
        self._handles_by_name: dict[str, list[str]] = {}

        unique: dict[Hashable, T] = {}
        for entity in entities:
            first = unique.setdefault(id(entity), entity)
            if name(first) != name(entity):
                raise ValueError(
                    f"Id {id(entity)!r} belongs to both {name(first)!r} and {name(entity)!r}"
                )

        by_slug: dict[str, list[T]] = {}
        for entity in unique.values():
            by_slug.setdefault(_slug(name(entity)) or "entity", []).append(entity)

        # Walk the entities, not the groups, so handles keep the order they were given in.
        for entity_id, entity in unique.items():
            slug = _slug(name(entity)) or "entity"
            has_twin = len(by_slug[slug]) > 1
            handle = f"@{slug}-{_short_hash(entity_id)}" if has_twin else f"@{slug}"
            if handle in self._entities:
                raise ValueError(f"Two entities would share the handle {handle}")
            self._entities[handle] = entity
            self._handle_by_id[entity_id] = handle
            self._handles_by_name.setdefault(_name_key(name(entity)), []).append(handle)

    def resolve(self, text: str | None) -> T | None:
        """The entity the model meant, or None if what it wrote does not name exactly one.

        Forgives case, accents, punctuation, a missing `@`, and the display name written in place
        of the handle. Never picks the closest match.
        """
        if not text:
            return None
        for handle in self._candidates(text):
            if handle in self._entities:
                return self._entities[handle]
        return None

    def handle_of(self, entity: T) -> str:
        """The handle for an entity. Raises `KeyError` if it was not in the list."""
        return self._handle_by_id[self._get_id(entity)]

    def _candidates(self, text: str) -> list[str]:
        if _slug_drops_letters(text):
            # "北京" and "上海" both slug to nothing, so only the full name can tell them apart.
            named = self._handles_by_name.get(_name_key(text), [])
            return named if len(named) == 1 else []
        slug = _slug(text)
        if not slug:
            return []
        twin = _TWIN_HANDLE.fullmatch(text.lower())
        twin_handles = [f"@{_slug(twin['name'])}-{twin['suffix']}"] if twin else []
        return [*twin_handles, f"@{slug}"]

    def __getitem__(self, handle: str) -> T:
        return self._entities[handle]

    def __iter__(self) -> Iterator[str]:
        return iter(self._entities)

    def __len__(self) -> int:
        return len(self._entities)

    def __repr__(self) -> str:
        return f"EntityHandles({list(self)})"


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _slug(text: str) -> str:
    """`L'Oréal Neverstab` → `l_oreal_neverstab`. Empty if no ASCII letters or digits remain."""
    return re.sub(r"[^a-z0-9]+", "_", _strip_accents(text).lower()).strip("_")


def _slug_drops_letters(text: str) -> bool:
    return any(char.isalnum() and not char.isascii() for char in _strip_accents(text))


def _name_key(text: str) -> str:
    """A display name for comparison: only case, spacing and a leading `@` are ignored."""
    folded = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(folded.strip().lstrip("@").split())


def _short_hash(entity_id: Hashable) -> str:
    # Hashed rather than cut from the id: UUIDv7 ids minted close together start the same.
    return hashlib.sha256(str(entity_id).encode()).hexdigest()[:8]
