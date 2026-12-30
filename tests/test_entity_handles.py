from dataclasses import dataclass
from operator import itemgetter
from uuid import UUID

import pytest

from entity_handles import EntityHandles


@dataclass(frozen=True)
class Entity:
    name: str
    id: UUID | str | int


MUSKAT = Entity("Muskat Purplefoot", UUID("117c5e6e-772e-4c99-9f51-be409997ae91"))
LOREAL = Entity("L'Oréal Neverstab", UUID("846f56ff-0d7e-4f0e-9a39-0d8d6f6f2c11"))
ARCHIVE = Entity("Archive", 1)
OTHER_ARCHIVE = Entity("archive!", 2)
BEIJING = Entity("北京", "beijing")


@pytest.mark.parametrize(
    ("name", "handle"),
    [
        ("Muskat Purplefoot", "@muskat_purplefoot"),
        ("L'Oréal Neverstab", "@l_oreal_neverstab"),
        ("Zhaak (Jacques) Sommé", "@zhaak_jacques_somme"),
        ("  The   Archive  ", "@the_archive"),
        ("北京", "@entity"),
        ("", "@entity"),
    ],
)
def test_handles_come_from_names(name, handle):
    assert list(EntityHandles([Entity(name, 1)])) == [handle]


def test_is_a_mapping_of_handle_to_entity_in_the_order_given():
    twins_apart = [ARCHIVE, MUSKAT, OTHER_ARCHIVE]

    assert list(EntityHandles(twins_apart).values()) == twins_apart


def test_every_twin_is_marked():
    handles = EntityHandles([ARCHIVE, OTHER_ARCHIVE])

    assert "@archive" not in handles
    assert handles.handle_of(ARCHIVE).startswith("@archive-")
    assert handles.handle_of(ARCHIVE) != handles.handle_of(OTHER_ARCHIVE)


def test_twins_with_uuid7_ids_from_the_same_minute_stay_distinct():
    first = Entity("Guard", UUID("01a2c471-0000-7000-8000-000000000001"))
    second = Entity("Guard", UUID("01a2c471-0000-7000-8000-000000000002"))

    assert len(EntityHandles([first, second])) == 2


def test_the_same_entity_twice_gets_one_plain_handle():
    assert list(EntityHandles([MUSKAT, MUSKAT])) == ["@muskat_purplefoot"]


def test_one_id_under_two_names_raises():
    with pytest.raises(ValueError, match="belongs to both 'Archive' and 'Guard'"):
        EntityHandles([ARCHIVE, Entity("Guard", ARCHIVE.id)])


def test_accessors_support_other_shapes():
    row = {"title": "Muskat Purplefoot", "pk": 7}

    handles = EntityHandles([row], name=itemgetter("title"), id=itemgetter("pk"))

    assert handles.resolve("@muskat_purplefoot") is row
    assert handles.handle_of(row) == "@muskat_purplefoot"


def test_handle_of_an_entity_that_was_not_offered_raises():
    with pytest.raises(KeyError):
        EntityHandles([MUSKAT]).handle_of(ARCHIVE)


@pytest.mark.parametrize(
    "text",
    [
        "@l_oreal_neverstab",
        "l_oreal_neverstab",
        " @@L_Oreal_Neverstab ",
        "`@l_oreal_neverstab`",
        "L'Oréal Neverstab",
        "L'Oreal Neverstab",
    ],
)
def test_resolve_forgives_how_the_handle_was_written(text):
    assert EntityHandles([MUSKAT, LOREAL]).resolve(text) == LOREAL


@pytest.mark.parametrize("text", ["@muskat", "@muskat_purplefeet", "@nobody", "?", " ", "", None])
def test_resolve_never_guesses(text):
    assert EntityHandles([MUSKAT, BEIJING]).resolve(text) is None


def test_resolve_needs_the_full_handle_for_a_twin():
    handles = EntityHandles([ARCHIVE, OTHER_ARCHIVE])
    handle = handles.handle_of(ARCHIVE)

    assert handles.resolve("Archive") is None
    assert handles.resolve(handle) == ARCHIVE
    assert handles.resolve(f"`{handle.removeprefix('@').upper()}`") == ARCHIVE


def test_a_name_that_looks_like_a_twin_handle_still_resolves():
    agent = Entity("Agent-12345678", 1)

    assert EntityHandles([agent]).resolve("Agent-12345678") == agent


@pytest.mark.parametrize("name", ["北京", "Team 北京"])
def test_names_outside_ascii_resolve_only_by_handle_or_full_name(name):
    entity = Entity(name, 1)
    handles = EntityHandles([entity])

    assert handles.resolve(handles.handle_of(entity)) == entity
    assert handles.resolve(name) == entity
    assert handles.resolve(name.replace("北京", "上海")) is None


def test_non_ascii_twins_resolve_by_full_name():
    shanghai = Entity("上海", "shanghai")

    assert EntityHandles([BEIJING, shanghai]).resolve("上海") == shanghai
