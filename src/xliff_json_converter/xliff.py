"""XLIFF 1.2 and 2.0 reading and writing with the standard library. Inline x and ph elements become tokens."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any

XLIFF_NS = "urn:oasis:names:tc:xliff:document:1.2"
NS = "{" + XLIFF_NS + "}"
XLIFF2_NS = "urn:oasis:names:tc:xliff:document:2.0"
NS2 = "{" + XLIFF2_NS + "}"
ET.register_namespace("", XLIFF_NS)
VERSIONS = ("1.2", "2.0")
SUPPORTED_INLINE = ("x", "ph")
# A token with any number of backslashes before it. On the way out of XLIFF, literal text that looks
# like a token gets an odd number of backslashes (an escaped literal); a real placeholder gets an even
# number (usually none). Backslashes anywhere else are left alone.
ESCAPED_TOKEN = re.compile(r"(\\*)(\{(x|ph):([^}]*)\})")
# Characters XML 1.0 cannot carry; writing them would produce a file that cannot be read back.
XML_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


class XliffError(ValueError):
    pass


@dataclass
class Unit:
    id: str
    source: str
    target: str | None = None
    state: str | None = None
    notes: list[str] = field(default_factory=list)


@dataclass
class Document:
    source_lang: str
    target_lang: str | None
    units: list[Unit]
    version: str = "1.2"


def _escape(text: str, before_element: bool) -> str:
    """Escape literal text so it cannot be mistaken for a placeholder token in JSON."""
    text = ESCAPED_TOKEN.sub(lambda m: m.group(1) * 2 + "\\" + m.group(2), text)
    if before_element:
        # Backslashes right before a real token are doubled so the token stays unescaped.
        text = re.sub(r"(\\+)$", lambda m: m.group(1) * 2, text)
    return text


def _text(element: ET.Element, ns: str = NS, supported: tuple[str, ...] = SUPPORTED_INLINE) -> str:
    children = list(element)
    parts = [_escape(element.text or "", bool(children))]
    for i, child in enumerate(children):
        tag = child.tag.replace(ns, "")
        if tag not in supported:
            allowed = " and ".join(f"<{t}>" for t in supported)
            raise XliffError(
                f"inline element <{tag}> is not supported; only {allowed} {'is' if len(supported) == 1 else 'are'}"
            )
        if child.text or len(child):
            raise XliffError(
                f'<{tag} id="{child.get("id", "")}"> has content; only empty placeholders are supported'
            )
        pid = child.get("id", "")
        if "}" in pid:
            raise XliffError(f'placeholder id "{pid}" contains "}}", which cannot be written as a token')
        parts.append(f"{{{tag}:{pid}}}")
        parts.append(_escape(child.tail or "", i + 1 < len(children)))
    return "".join(parts)


def parse(text: str) -> Document:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise XliffError(f"not well-formed XML: {exc}") from exc
    if root.tag == NS2 + "xliff" and root.get("version") == "2.0":
        return _parse_20(root)
    if root.tag != NS + "xliff" or root.get("version") != "1.2":
        raise XliffError("only XLIFF 1.2 and 2.0 documents are supported")
    files = root.findall(NS + "file")
    if not files:
        raise XliffError("no <file> element")
    file_el = files[0]
    langs = (file_el.get("source-language", ""), file_el.get("target-language"))
    for other in files[1:]:
        if (other.get("source-language", ""), other.get("target-language")) != langs:
            raise XliffError("<file> elements have different languages; split the document first")
    units: list[Unit] = []
    seen: set[str] = set()
    for tu in (tu for f in files for tu in f.iter(NS + "trans-unit")):
        uid = tu.get("id")
        if not uid:
            raise XliffError("trans-unit without an id")
        if uid in seen:
            raise XliffError(f'duplicate trans-unit id "{uid}"')
        seen.add(uid)
        source = tu.find(NS + "source")
        if source is None:
            raise XliffError(f'trans-unit "{uid}" has no <source>')
        target = tu.find(NS + "target")
        units.append(
            Unit(
                id=uid,
                source=_text(source),
                target=_text(target) if target is not None else None,
                state=target.get("state") if target is not None else None,
                notes=[(n.text or "").strip() for n in tu.findall(NS + "note")],
            )
        )
    return Document(langs[0], langs[1], units)


def _parse_20(root: ET.Element) -> Document:
    """Read XLIFF 2.0: one segment per unit, unit-level notes, segment state, inline <ph>."""
    if root.find(NS2 + "file") is None:
        raise XliffError("no <file> element")
    units: list[Unit] = []
    seen: set[str] = set()
    for unit_el in root.iter(NS2 + "unit"):
        uid = unit_el.get("id")
        if not uid:
            raise XliffError("unit without an id")
        if uid in seen:
            raise XliffError(f'duplicate unit id "{uid}"')
        seen.add(uid)
        segments = unit_el.findall(NS2 + "segment")
        if len(segments) != 1:
            raise XliffError(f'unit "{uid}" has {len(segments)} segments; exactly one is supported')
        if unit_el.find(NS2 + "ignorable") is not None:
            raise XliffError(f'unit "{uid}" has an <ignorable>; ignorable content is not supported')
        segment = segments[0]
        source = segment.find(NS2 + "source")
        if source is None:
            raise XliffError(f'unit "{uid}" has no <source>')
        target = segment.find(NS2 + "target")
        notes_el = unit_el.find(NS2 + "notes")
        notes = [] if notes_el is None else [(n.text or "").strip() for n in notes_el.findall(NS2 + "note")]
        units.append(
            Unit(
                id=uid,
                source=_text(source, NS2, ("ph",)),
                target=_text(target, NS2, ("ph",)) if target is not None else None,
                state=segment.get("state"),
                notes=notes,
            )
        )
    return Document(root.get("srcLang", ""), root.get("trgLang"), units, "2.0")


def _fill(element: ET.Element, text: str, ns: str = NS, ph_only: bool = False) -> None:
    """Write token text as mixed content. `\\{ph:N}` (odd backslashes) is literal text, not a token."""
    element.text = None
    last: ET.Element | None = None

    def add_text(piece: str) -> None:
        if not piece:
            return
        if last is None:
            element.text = (element.text or "") + piece
        else:
            last.tail = (last.tail or "") + piece

    pos = 0
    for match in ESCAPED_TOKEN.finditer(text):
        add_text(text[pos : match.start()])
        slashes = len(match.group(1))
        add_text("\\" * (slashes // 2))
        if slashes % 2:
            add_text(match.group(2))
        else:
            tag = "ph" if ph_only else match.group(3)
            last = ET.SubElement(element, ns + tag, {"id": match.group(4)})
        pos = match.end()
    add_text(text[pos:])


def build(doc: Document, version: str | None = None) -> str:
    version = version or doc.version
    if version not in VERSIONS:
        raise XliffError(f"unsupported XLIFF version {version!r}; use 1.2 or 2.0")
    if version == "2.0":
        return _build_20(doc)
    root = ET.Element(NS + "xliff", {"version": "1.2"})
    attrs = {"source-language": doc.source_lang, "datatype": "plaintext", "original": "converted"}
    if doc.target_lang:
        attrs["target-language"] = doc.target_lang
    file_el = ET.SubElement(root, NS + "file", attrs)
    body = ET.SubElement(file_el, NS + "body")
    for unit in doc.units:
        tu = ET.SubElement(body, NS + "trans-unit", {"id": unit.id})
        _fill(ET.SubElement(tu, NS + "source"), unit.source)
        if unit.target is not None or unit.state:
            # 1.2 keeps `state` on <target>, so a stateful unit without a target gets an empty one.
            target = ET.SubElement(tu, NS + "target")
            if unit.state:
                target.set("state", unit.state)
            _fill(target, unit.target or "")
        for note in unit.notes:
            ET.SubElement(tu, NS + "note").text = note
    _indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=False) + "\n"


TEXT_ELEMENTS = ("source", "target", "note")


def _indent(element: ET.Element, level: int = 0) -> None:
    """Pretty-print structure without touching mixed content inside source, target, and note.

    `ET.indent` adds whitespace to the tail of an inline element at the end of a source
    or target, which changes the translatable text on the next parse.
    """
    if element.tag.rsplit("}", 1)[-1] in TEXT_ELEMENTS or not len(element):
        return
    pad = "\n" + "  " * (level + 1)
    element.text = pad
    for child in element:
        _indent(child, level + 1)
        child.tail = pad
    child.tail = "\n" + "  " * level


def _build_20(doc: Document) -> str:
    """Write XLIFF 2.0. `{x:N}` tokens are written as <ph>, since 2.0 has no <x> element."""
    # Elements are built unqualified with an explicit xmlns, because the module registers the
    # 1.2 namespace as ElementTree's default prefix.
    root = ET.Element("xliff", {"xmlns": XLIFF2_NS, "version": "2.0", "srcLang": doc.source_lang})
    if doc.target_lang:
        root.set("trgLang", doc.target_lang)
    file_el = ET.SubElement(root, "file", {"id": "f1"})
    for unit in doc.units:
        unit_el = ET.SubElement(file_el, "unit", {"id": unit.id})
        if unit.notes:
            notes_el = ET.SubElement(unit_el, "notes")
            for note in unit.notes:
                ET.SubElement(notes_el, "note").text = note
        segment = ET.SubElement(unit_el, "segment")
        if unit.state:
            segment.set("state", unit.state)
        _fill(ET.SubElement(segment, "source"), unit.source, "", ph_only=True)
        if unit.target is not None:
            _fill(ET.SubElement(segment, "target"), unit.target, "", ph_only=True)
    _indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=False) + "\n"


def _nest(flat: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Group dotted ids into nested objects: `menu.file.open` -> {"menu": {"file": {"open": {...}}}}."""
    tree: dict[str, Any] = {}
    for uid in sorted(flat):
        parts = uid.split(".")
        if any(not p for p in parts):
            raise XliffError(f'id "{uid}" has an empty segment and cannot be nested')
        node = tree
        for i, part in enumerate(parts[:-1]):
            child = node.setdefault(part, {})
            if _is_leaf(child):
                raise XliffError(f'id "{uid}" conflicts with unit "{".".join(parts[: i + 1])}" when nesting')
            node = child
        if parts[-1] in node:
            raise XliffError(f'id "{uid}" conflicts with a group of the same name when nesting')
        node[parts[-1]] = flat[uid]
    return tree


def _is_leaf(entry: Any) -> bool:
    return isinstance(entry, dict) and isinstance(entry.get("source"), str)


def _is_group(entry: Any) -> bool:
    # A group may hold a child named `source` (from an id such as `a.source`); that child is an object.
    return (
        isinstance(entry, dict)
        and bool(entry)
        and not _is_leaf(entry)
        and ("source" not in entry or isinstance(entry["source"], dict))
    )


def _flatten(tree: dict[str, Any], prefix: str = "", flat: dict[str, Any] | None = None) -> dict[str, Any]:
    flat = {} if flat is None else flat
    for key, entry in tree.items():
        uid = f"{prefix}{key}"
        if _is_group(entry):
            _flatten(entry, uid + ".", flat)
        elif uid in flat:
            raise XliffError(f'unit "{uid}" appears more than once (flat and nested)')
        else:
            flat[uid] = entry
    return flat


def to_json(doc: Document, nested: bool = False) -> dict[str, Any]:
    units = {
        u.id: {
            "source": u.source,
            **({"target": u.target} if u.target is not None else {}),
            **({"state": u.state} if u.state else {}),
            "notes": u.notes,
        }
        for u in doc.units
    }
    return {
        "xliff_version": doc.version,
        "source_language": doc.source_lang,
        "target_language": doc.target_lang,
        "units": _nest(units) if nested else units,
    }


def from_json(data: Any) -> Document:
    if not isinstance(data, dict) or not isinstance(data.get("units"), dict):
        raise XliffError("JSON must be an object with a `units` object")
    units: list[Unit] = []
    for uid, entry in _flatten(data["units"]).items():
        if not uid:
            raise XliffError("a unit has an empty id")
        _check_xml_text(uid, f'unit id "{uid}"')
        if not isinstance(entry, dict) or not isinstance(entry.get("source"), str):
            raise XliffError(f'unit "{uid}" needs a string `source`')
        notes = entry.get("notes", [])
        if not isinstance(notes, list) or not all(isinstance(n, str) for n in notes):
            raise XliffError(f'unit "{uid}": `notes` must be a list of strings')
        target = entry.get("target")
        if target is not None and not isinstance(target, str):
            raise XliffError(f'unit "{uid}": `target` must be a string')
        state = entry.get("state")
        if state is not None and not isinstance(state, str):
            raise XliffError(f'unit "{uid}": `state` must be a string')
        for name, value in (
            ("source", entry["source"]),
            ("target", target),
            ("state", state),
            *[("notes", n) for n in notes],
        ):
            _check_xml_text(value, f'unit "{uid}": `{name}`')
        units.append(Unit(uid, entry["source"], target, state, notes))
    version = str(data.get("xliff_version", "1.2"))
    if version not in VERSIONS:
        raise XliffError(f"unsupported `xliff_version` {version!r}; use 1.2 or 2.0")
    langs = []
    for key in ("source_language", "target_language"):
        value = data.get(key)
        if value is not None and not isinstance(value, str):
            raise XliffError(f"`{key}` must be a string or null")
        _check_xml_text(value, f"`{key}`")
        langs.append(value)
    return Document(langs[0] or "", langs[1], units, version)


def _check_xml_text(value: str | None, where: str) -> None:
    if value and XML_ILLEGAL.search(value):
        raise XliffError(f"{where} contains a character that XML cannot hold")


def report_markdown(doc: Document, title: str = "XLIFF review") -> str:
    """Render a Markdown review table: one row per unit, plus counts of missing targets and states."""

    def cell(value: str) -> str:
        return value.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")

    missing = [u for u in doc.units if not u.target]
    states: dict[str, int] = {}
    for u in doc.units:
        states[u.state or "(none)"] = states.get(u.state or "(none)", 0) + 1
    lines = [
        f"# {title}",
        "",
        f"- XLIFF version: {doc.version}",
        f"- Languages: {doc.source_lang or '(unset)'} -> {doc.target_lang or '(unset)'}",
        f"- Units: {len(doc.units)}",
        f"- Missing targets: {len(missing)}" + (f" ({', '.join(u.id for u in missing)})" if missing else ""),
        "- States: " + ", ".join(f"{k}: {states[k]}" for k in sorted(states)),
        "",
        "| Id | State | Source | Target | Notes |",
        "| --- | --- | --- | --- | --- |",
    ]
    for u in sorted(doc.units, key=lambda unit: unit.id):
        target = cell(u.target) if u.target else "**missing**"
        lines.append(
            f"| {cell(u.id)} | {cell(u.state or '')} | {cell(u.source)} | {target} | {cell('; '.join(u.notes))} |"
        )
    return "\n".join(lines) + "\n"
