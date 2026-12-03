# Validation

Run from the project folder on Linux with Python 3.12. Tests and lint ran in a virtualenv with `pip install -e ".[dev]"`. CLI checks ran from a separate fresh virtualenv with a non-editable `pip install .`.

## Commands Run

```bash
pytest -q
ruff check src tests
ruff format --check src tests

xliff-json-converter to-json examples/messages.xlf --out <scratch>/messages.json --fail-on-missing   # exit code checked
xliff-json-converter to-xliff <scratch>/messages.json --out <scratch>/messages.xlf
xliff-json-converter to-json examples/invalid.xlf                                                  # exit code checked
xliff-json-converter --version
```

## Input Used

- `examples/messages.xlf`: XLIFF 1.2 with four units. `greet` has a placeholder, a state, and a note. `save` has a final translation. `delete` has a placeholder and an empty target in state `needs-translation`. `cancel` has no target.
- `examples/invalid.xlf`: an XLIFF 2.0 header without the 2.0 namespace.
- `examples/messages-2.0.xlf`: XLIFF 2.0 with three dotted ids (`menu.file.open` with a trailing-position `ph` and a note, `menu.file.close`, `menu.help` with no target).

## Output Produced

### Tests and lint

- `pytest -q`: `16 passed in 0.03s` (Note 2026-11-24: count at the time of this section; the suite is now 27 tests, see below.)
- `ruff check src tests`: `All checks passed!`
- `ruff format --check src tests`: `8 files already formatted`

### JSON conversion

Stdout, in units order `cancel`, `delete`, `greet`, `save`:

- `greet`: source `Hello, {x:1}!`, target `Hallo, {x:1}!`, state `translated`, notes `["Shown on the home page"]`.
- `save`: source `Save`, target `Speichern`, state `final`.
- `delete`: source `Delete {ph:2} permanently`, target `""`, state `needs-translation`.
- `cancel`: source `Cancel`, no target key.

Stderr: `unit delete has no target` and `unit cancel has no target`. The empty target of `delete` counts as missing, as intended.

### Round trip

`to-xliff` on the JSON output produced four `trans-unit` elements. The placeholders came back as `<x id="1" />` and `<ph id="2" />`, the note and state were kept, and the `cancel` unit had no `<target>`. Attribute order changed, which the README allows.

### Exit codes (clean install)

| Command | Exit |
| --- | --- |
| `to-json messages.xlf --fail-on-missing` | 1 (two units have no target) |
| `to-json messages.xlf` | 0 |
| `to-xliff messages.json` | 0 |
| `to-json invalid.xlf` | 2, with `only XLIFF 1.2 documents are supported` on stderr (Note 2026-11-24: since 2.0 support the message is `only XLIFF 1.2 and 2.0 documents are supported`) |

## Why This Demonstrates Correct Behavior

- Placeholders become tokens in JSON and elements in XLIFF, so an editor cannot silently drop them without the round-trip test noticing.
- The empty target in `delete` is reported, which matches its `needs-translation` state.
- The round-trip test in `tests/test_xliff.py` checks ids, sources, targets, states, and notes, so ids and states do not change when the file is converted.

## XLIFF 2.0, Nested JSON, and Markdown Report (2026-11-24)

Run in a project virtualenv (`python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`, Python 3.13).

```text
$ pytest -q
27 passed in 0.03s
$ ruff check src tests
All checks passed!
$ ruff format --check src tests
9 files already formatted
```

| Command | Exit | Result |
| --- | --- | --- |
| `to-json examples/messages-2.0.xlf --nested --out n.json` | 0 | `units.menu.file.open`, `units.menu.file.close`, `units.menu.help`; `xliff_version` `"2.0"`; stderr `unit menu.help has no target` |
| `to-xliff n.json --out n.xlf` | 0 | XLIFF 2.0 with `srcLang="en" trgLang="de"`, `<notes>` on `menu.file.open`, `<source>Open <ph id="1" /></source>` with no added whitespace |
| `to-xliff n.json --xliff-version 1.2 --out n12.xlf` | 0 | XLIFF 1.2 with three `trans-unit` elements and the note kept |
| `report examples/messages.xlf --fail-on-missing --out r.md` | 1 | Summary `Units: 4`, `Missing targets: 2 (delete, cancel)`, table rows in id order with `**missing**` for `cancel` and `delete` |
| `to-json examples/invalid.xlf` | 2 | `only XLIFF 1.2 and 2.0 documents are supported` |

`diff <(to-json examples/messages-2.0.xlf) <(to-json n.xlf)` printed nothing, so the 2.0 to nested JSON to 2.0 round trip is lossless for this file.

Report excerpt for `examples/messages-2.0.xlf`:

```markdown
| Id | State | Source | Target | Notes |
| --- | --- | --- | --- | --- |
| menu.file.close | final | Close | Schließen |  |
| menu.file.open | translated | Open {ph:1} | {ph:1} öffnen | File menu entry |
| menu.help | initial | Help | **missing** |  |
```

A bug found while adding 2.0: `ET.indent` put a newline and spaces after an inline element at the end of a source or target, so `Open {ph:1}` came back as `Open {ph:1}\n        `. The writer now uses its own indenter that skips `source`, `target`, and `note`; `test_trailing_placeholder_survives_pretty_printing` covers both versions.

## Docs Review (2026-11-24)

A docs review checked the README and planning docs against the code (Python 3.13.18, project `.venv`). The code and output were not changed; the new defects are in `issues.md`. The defects shown below were fixed on 2026-12-03; see the next section.

```text
$ pytest -q
27 passed in 0.03s
$ xliff-json-converter to-json multi.xlf          # XLIFF 1.2, two <file> elements (units a1 and b1)
... "units": {"a1": {...}} ...                     # b1 missing, exit 0
$ xliff-json-converter to-json pc.xlf             # 2.0 source with <pc id="1">here</pc>
xliff-json-converter: inline element <pc> is not supported; only <ph> is     # exit 2
$ xliff-json-converter to-json examples/invalid.xlf
xliff-json-converter: only XLIFF 1.2 and 2.0 documents are supported         # exit 2
$ xliff-json-converter to-json multi2.xlf         # 2.0, two files, one unit with <ignorable>
... a1 and b1 both present, ignorable dropped ...  # exit 0
$ xliff-json-converter to-json src.xlf --nested --out src.json   # id "a.source"; exit 0
$ xliff-json-converter to-xliff src.json
xliff-json-converter: unit "a" needs a string `source`                       # exit 2
$ xliff-json-converter to-json examples/messages.xlf --out missing-dir/x.json
Traceback ... FileNotFoundError ...                                          # exit 1
```

## Pre-release Fixes (2026-12-03)

Run in a scratch copy of the project with the release test command (`python3 -m venv .venv && . .venv/bin/activate && pip install -q -e ".[dev]" && pytest -q && ruff check src tests`), Python 3.13.18, pytest 9.2.0, ruff 0.17.6. CLI checks used a second fresh virtualenv with a non-editable `pip install .`.

```text
$ pytest -q
53 passed in 0.08s
$ ruff check src tests
All checks passed!
$ ruff format --check src tests
10 files already formatted
```

Each defect from the docs review was reproduced before the fix and re-run after it. Regression tests are in `tests/test_release_fixes.py`.

| Defect | Before | After |
| --- | --- | --- |
| 1.2 document with two `<file>` elements (`multi.xlf` from `issues.md`) | JSON held `a1` only; exit 0 | `a1` and `b1` both in `units`; exit 0. Files with different languages exit 2 |
| 2.0 unit with `<ignorable>` | ignorable dropped; exit 0 | `unit "u" has an <ignorable>; ignorable content is not supported`; exit 2 |
| `to-json examples/messages-2.0.xlf`, then `to-xliff --xliff-version 1.2` | `menu.help` written without its `initial` state | `menu.help` written with `<target state="initial" />` |
| `to-json --nested` on id `a.source`, then `to-xliff` | `` unit "a" needs a string `source` ``; exit 2 | `trans-unit id="a.source"` written; exit 0 |
| 1.2 source `Use {ph:name} here` through JSON and back | `<source>Use <ph id="name" /> here</source>` | JSON `"Use \\{ph:name} here"`; XLIFF `<source>Use {ph:name} here</source>` |
| `to-json examples/messages.xlf --out missing-dir/x.json` | `FileNotFoundError` traceback; exit 1 | `cannot write missing-dir/x.json: No such file or directory`; exit 2 |
| 1.2 `<ph id="1">&lt;b&gt;</ph>` | `{ph:1}`; the native code `<b>` was dropped; exit 0 | `has content; only empty placeholders are supported`; exit 2 |
| JSON `"state": 5` or `"target_language": 7` | `TypeError: cannot serialize 5 (type int)` traceback; exit 1 | `` `state` must be a string ``; exit 2 |
| JSON with both `"a.b"` and `{"a": {"b": ...}}` | one unit silently overwrote the other | `unit "a.b" appears more than once (flat and nested)`; exit 2 |
| JSON source containing U+0001 | exit 0 with an XLIFF file that no XML parser can read | `contains a character that XML cannot hold`; exit 2 |

The documented paths were re-run with the clean install and are unchanged:

| Command | Exit | Result |
| --- | --- | --- |
| `to-json examples/messages.xlf --out messages.json --fail-on-missing` | 1 | stderr `unit delete has no target`, `unit cancel has no target` |
| `to-json examples/messages.xlf` | 0 | |
| `to-xliff messages.json --out messages.xlf` | 0 | `<source>Hello, <x id="1" />!</source>`, note and states kept, `cancel` has no `<target>` |
| `report examples/messages.xlf --fail-on-missing --out review.md` | 1 | `Units: 4`, `Missing targets: 2 (delete, cancel)` |
| `to-json examples/messages-2.0.xlf --nested --out n.json`, `to-xliff n.json --out n.xlf` | 0, 0 | `<source>Open <ph id="1" /></source>`; `diff` of the two `to-json` outputs is empty |
| `to-json examples/invalid.xlf` | 2 | `only XLIFF 1.2 and 2.0 documents are supported` |
| `--version` | 0 | `xliff-json-converter 0.1.0` |

## Not Verified

- XLIFF files (1.2 or 2.0) produced by real CAT tools. The fixtures are hand-written.
- 2.0 output against the OASIS XML schema; it was checked by re-parsing only.
- Files with inline elements other than `x` and `ph` (see `issues.md`).
