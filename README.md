# xliff-json-converter

`xliff-json-converter` is a standard-library Python CLI that converts XLIFF 1.2 and 2.0 translation files to JSON (flat or nested, in the converter's own schema described below) and back, and writes a Markdown review report. It keeps unit ids, notes, and translation states, and it turns inline `x` and `ph` placeholders into tokens so they survive a JSON edit and come back as elements.

## Safe Public Boundary

Local source and locale files only; no calls to translation vendors or machine translation services. The converter reads and writes files; it does not translate or validate translation quality.

## Install

```bash
pip install .
# or, for development
pip install -e ".[dev]"
```

Requires Python 3.11+ (tested on 3.12 and 3.13). No runtime dependencies: XML is handled with the standard library's `xml.etree.ElementTree` (not lxml).

## Usage

```bash
xliff-json-converter to-json messages.xlf [--out messages.json] [--nested] [--fail-on-missing]
xliff-json-converter to-xliff messages.json [--out messages.xlf] [--xliff-version 1.2|2.0]
xliff-json-converter report messages.xlf [--out review.md] [--fail-on-missing]
```

Run from source without installing:

```bash
PYTHONPATH=src python -m xliff_json_converter to-json examples/messages.xlf
```

Every subcommand writes to stdout unless `--out` is given; `--out` overwrites the file, and its directory must already exist (if it cannot be written, the command exits 2 with a message). Missing-target messages go to stderr. `report` reads XLIFF only (not the JSON). `xliff-json-converter --version` prints the version.

## JSON Format

The JSON is this tool's own interchange schema, not the plain key-to-string locale format that runtime libraries such as i18next or react-intl load. Producing that shape from `units` is left to a small script of your own.

```json
{
  "xliff_version": "1.2",
  "source_language": "en",
  "target_language": "de",
  "units": {
    "greet": {"source": "Hello, {x:1}!", "target": "Hallo, {x:1}!", "state": "translated", "notes": ["Home page"]},
    "cancel": {"source": "Cancel", "notes": []}
  }
}
```

- `xliff_version` records the version that was read (`1.2` or `2.0`). `to-xliff` writes that version unless `--xliff-version` is given; a JSON file without the key is written as 1.2.
- `units` is keyed by the XLIFF `trans-unit` (1.2) or `unit` (2.0) id. Ids must be unique, including across `<file>` elements and between the flat and nested forms of the same id in one JSON file.
- With `--nested`, dotted ids become nested objects: `menu.file.open` is written as `{"menu": {"file": {"open": {...}}}}`. `to-xliff` accepts either shape; an object with a string `source` is a unit, anything else is a group. Ids that cannot be nested (`a` next to `a.b`, or an empty segment such as `a..b`) exit 2. An id with a segment named `source` (for example `a.source`) nests as a group holding a `source` object, and `to-xliff` reads it back as that id.
- `target` and `state` are optional. A unit with no target has no `target` key. `state`, `source_language`, and `target_language` must be strings (the languages may be `null`); text that XML cannot hold, such as control characters, exits 2.
- Inline `<x id="N"/>` and `<ph id="N"/>` elements appear as `{x:N}` and `{ph:N}` tokens. Edit around the tokens; do not remove them. XLIFF 2.0 has no `<x>`, so `{x:N}` is written as `<ph id="N"/>` in 2.0 output. Literal text in the XLIFF that only looks like a token gets a backslash in front: the source `Use {ph:name} here` becomes the string `Use \{ph:name} here` (written `"Use \\{ph:name} here"` in the JSON file) and goes back to XLIFF as plain text. So in JSON, `{ph:...}` and `{x:...}` are placeholders and `\{ph:...}` is literal text. A literal backslash directly before a placeholder is doubled (`C:\\{ph:1}` is `C:\` followed by a placeholder); backslashes anywhere else are left alone.
- Placeholders must be empty elements. A 1.2 `<ph>` holding native code (for example `<ph id="1">&lt;b&gt;</ph>`) exits 2 rather than losing that content, and so does a placeholder id containing `}`.
- Notes are read with leading and trailing whitespace trimmed; note attributes (`from`, `category`, ...) are not kept.
- `to-xliff` writes no XML declaration. The 1.2 `<file>` gets `datatype="plaintext"` and `original="converted"`; the 2.0 `<file>` gets `id="f1"`. A JSON file without `source_language` writes an empty source language.

## XLIFF 2.0

- The root must be `<xliff version="2.0">` in the 2.0 namespace; `version="2.1"` is rejected.
- Each `unit` must hold exactly one `segment`; units with several segments, or with an `<ignorable>`, are rejected with exit 2.
- Units from every `<file>` are read and merged; `to-xliff` writes them back into one `<file id="f1">`.
- Unit-level `<notes><note>` become `notes`, the segment `state` becomes `state`, and `srcLang`/`trgLang` become the languages.
- `state` is copied verbatim between versions; a 1.2 state such as `needs-translation` is not mapped to a 2.0 state.
- In 1.2, `state` lives on `<target>`, so a unit with a `state` but no `target` (for example a 2.0 `initial` segment with no target) is written as 1.2 with an empty `<target state="initial" />`. Read back, it has an empty target, which still counts as missing.

## Review Report

`report` prints a Markdown summary (version, languages, unit count, missing targets, state counts) and a table with one row per unit in id order: id, state, source, target (or **missing**), and notes. Text is shown in token form, as in the JSON. Pipes in text are escaped so the table stays intact.

## Behaviour

- Units from every `<file>` are read, in both versions, and `to-xliff` writes them into a single `<file>`. In 1.2 every `<file>` must have the same `source-language` and `target-language` (otherwise exit 2), and the file boundaries and `original` names are not kept.
- `trans-unit`s inside `<group>` elements are read; the groups themselves are not kept.
- `to-json` writes units in sorted id order.
- A unit is reported as missing its target when the target is absent or empty. Each one is named on stderr.
- `to-xliff` writes an XLIFF 1.2 or 2.0 file with the source and target language attributes, each unit's source, target, state, and notes. Pretty-printing never adds whitespace inside `source`, `target`, or `note`.
- Round trip: XLIFF to JSON to XLIFF keeps ids, notes, states, and placeholders. Attribute order and whitespace may change.

## Exit Codes

| Code | Meaning |
| --- | --- |
| 0 | Conversion succeeded. Missing targets are reported but do not fail unless `--fail-on-missing` is set. |
| 1 | `--fail-on-missing` is set and at least one unit has no target. |
| 2 | The input could not be read, is not well-formed, is not XLIFF 1.2 or 2.0, uses an unsupported structure, or is invalid JSON for `to-xliff`; or `--out` could not be written. |


## Non-goals

- XLIFF 2.0 units with several segments or with `ignorable` content (both rejected), and XLIFF 2.1 (rejected).
- Inline elements other than `x` and `ph` in 1.2, or other than `ph` in 2.0 (for example `g`, `bpt`, `pc`, `sc`/`ec`, `mrk`). These are rejected with exit 2 rather than dropped.
- Preserving every XML attribute on every element; only ids, states, notes, and placeholders are kept.
- Translation, validation of translation quality, or any network call.

## Development

```bash
pip install -e ".[dev]"
pytest -q
ruff check src tests
```

See [validation.md](validation.md) for the executed evidence, [issues.md](issues.md) for known defects, and [backlog.md](backlog.md) for planned work.
