# entity-handles

Language models are bad at copying UUIDs. Give them `@muskat_purplefoot` instead of `117c5e6e-772e-4c99-9f51-be409997ae91`, and turn what they write back into the right record.

One small Python class. No dependencies.

## The problem

Say you show a model a list of records and ask it to pick one. It has to tell you which one it picked, and the obvious way is by id:

```
117c5e6e-772e-4c99-9f51-be409997ae91: Muskat Purplefoot, a vintner
846f56ff-0d7e-4f0e-9a39-0d8d6f6f2c11: L'Oréal Neverstab, a duelist
```

A UUID is 36 characters with no meaning, and one wrong character makes it useless. At [Hidden Door](https://www.hiddendoor.co) we replayed eight production prompts three times each on gpt-oss-120b. We counted the responses with at least one corrupted id:

| What the model copied | Corrupted responses |
| --- | --- |
| UUIDs | 7 of 24 |
| Handles made from names | 0 of 24 |

That is a small test on one model, but the fix is cheap:

```
@muskat_purplefoot: Muskat Purplefoot, a vintner
@l_oreal_neverstab: L'Oréal Neverstab, a duelist
```

## Install

Python 3.10 or newer. Install from GitHub; the package is not on PyPI.

```bash
pip install git+https://github.com/HiddenDoor/entity-handles
```

While the repository is private, you need access to it, and SSH is the simplest way in:

```bash
pip install git+ssh://git@github.com/HiddenDoor/entity-handles
```

## Use

```python
from dataclasses import dataclass
from uuid import UUID

from entity_handles import EntityHandles


@dataclass
class Character:
    id: UUID
    name: str
    role: str


muskat = Character(UUID("117c5e6e-772e-4c99-9f51-be409997ae91"), "Muskat Purplefoot", "a vintner")
loreal = Character(UUID("846f56ff-0d7e-4f0e-9a39-0d8d6f6f2c11"), "L'Oréal Neverstab", "a duelist")

# 1. Make handles for the records in this prompt.
handles = EntityHandles([muskat, loreal])

# 2. Show the model handles, never ids.
menu = "\n".join(f"{handle}: {c.name}, {c.role}" for handle, c in handles.items())
prompt = f"Who guards the door? Answer with one handle.\n\n{menu}"

# 3. Turn its answer back into a record.
answer = "@muskat_purplefoot"  # from your model
character = handles.resolve(answer)
assert character is muskat

# 4. An answer that doesn't name exactly one record is None. Retry or skip it.
assert handles.resolve("@muskat") is None
```

Your records need a `name` and an `id`. If yours are dicts, or use other field names, say where to look:

```python
from operator import itemgetter

rows = [{"pk": 7, "title": "The Archive"}]
places = EntityHandles(rows, name=itemgetter("title"), id=itemgetter("pk"))
assert places.resolve("@the_archive") == rows[0]
```

## API

`EntityHandles(entities, *, name=..., id=...)` is the whole library. It is a read-only mapping from handle to record, so `items()`, `len()` and `in` work as they do on a dict.

| Call | Returns |
| --- | --- |
| `handles.resolve(text)` | The record the model meant, or `None` |
| `handles.handle_of(record)` | The handle for a record, for mentioning it elsewhere in the prompt. `KeyError` if it isn't in the list |
| `handles.items()` | Each handle and its record, in the order you gave them |
| `list(handles)` | Every handle, for example as the `enum` in a JSON schema |
| `handles["@the_archive"]` | The record for that exact handle, or `KeyError`. For model output, use `resolve` |

## What to expect

- **It forgives spelling, not identity.** `resolve` ignores case, accents, punctuation and a missing `@`, and accepts the display name in place of the handle. It never picks the closest match.
- **Records with the same name are all marked.** Two records called "Archive" become `@archive-6b86b273` and `@archive-d4735e3a`. A plain `@archive` then resolves to `None`, because it could mean either. The suffix is a short hash of the record's id.
- **The same record twice is fine.** It gets one handle. One id under two different names raises `ValueError`.
- **It works best with names in Latin script.** Handles are plain ASCII, so 北京 becomes `@entity`, or `@entity-` plus a hash when there are several. These still resolve correctly, by handle or by full name, but they aren't readable.
- **It reads one answer at a time.** It does not find handles inside a paragraph.
- **It can't tell a valid choice from a good one.** If the model picks the wrong character by the right handle, you get the wrong character.

## For coding agents

Use this library when a prompt lists records and the model must say which one it means. If you are adding it to a codebase:

1. Find where the prompt prints ids, and where the response's ids are parsed.
2. Build one `EntityHandles` from the exact records the prompt lists. Keep that object until the response is parsed.
3. Replace every id in the prompt with its handle, including in examples and instructions. Use `handles.items()` for the list and `handles.handle_of(record)` everywhere else.
4. Tell the model to answer with a handle copied from the list.
5. Pass each answer through `handles.resolve()`, one handle per call.
6. Handle `None`. Retry with `list(handles)` in the message, or drop that item. Do not fall back to fuzzy matching.

Rules:

- Save `record.id`, never the handle. A handle changes when the record is renamed or a same-named record joins the list.
- Build a new `EntityHandles` for each prompt. Do not cache or share one between prompts.
- Do not build handle strings yourself. Records with the same name need the suffix.

## Develop

```bash
uv run pytest
uv run ruff check
uv run ruff format --check
uv run pyright
```

The tests run the Python examples in this README.

## License

Not chosen yet. Until there is a `LICENSE` file, all rights are reserved by Hidden Door.
