import pytest
from sample_data import XLIFF

from xliff_json_converter.xliff import XliffError, build, from_json, parse, to_json


def test_parse_reads_ids_states_notes_and_placeholders():
    doc = parse(XLIFF)
    a, b = doc.units
    assert (a.id, a.source, a.target, a.state, a.notes) == (
        "a",
        "Hi {x:1}!",
        "Hallo {x:1}!",
        "translated",
        ["Greeting"],
    )
    assert (b.target, b.state) == (None, None)
    assert (doc.source_lang, doc.target_lang) == ("en", "de")


def test_json_round_trip_keeps_ids_notes_states_and_placeholders():
    original = parse(XLIFF)
    again = parse(build(from_json(to_json(original))))
    assert [(u.id, u.source, u.target, u.state, u.notes) for u in again.units] == [
        (u.id, u.source, u.target, u.state, u.notes) for u in original.units
    ]


def test_placeholders_become_elements_again():
    xml = build(from_json({"units": {"u": {"source": "A {x:9} B", "target": "C {x:9} D"}}}))
    assert '<x id="9" />' in xml
    assert "{x:9}" not in xml


def test_unsupported_inline_element_is_rejected():
    bad = XLIFF.replace('<x id="1"/>', '<g id="1">bold</g>', 1)
    with pytest.raises(XliffError, match="inline element <g>"):
        parse(bad)


def test_version_20_without_xliff_20_namespace_is_rejected():
    with pytest.raises(XliffError, match="only XLIFF 1.2"):
        parse('<xliff version="2.0"/>')


def test_duplicate_and_missing_ids_are_rejected():
    dup = XLIFF.replace('id="b"', 'id="a"')
    with pytest.raises(XliffError, match='duplicate trans-unit id "a"'):
        parse(dup)
    with pytest.raises(XliffError, match="without an id"):
        parse(XLIFF.replace('id="b"', ""))


def test_not_well_formed_xml_is_rejected():
    with pytest.raises(XliffError, match="not well-formed"):
        parse("<xliff")


@pytest.mark.parametrize(
    "bad, message",
    [
        ({"units": []}, "must be an object with a `units` object"),
        ({"units": {"u": {}}}, "needs a string `source`"),
        ({"units": {"u": {"source": "x", "notes": "n"}}}, "`notes` must be a list"),
        ({"units": {"u": {"source": "x", "target": 3}}}, "`target` must be a string"),
    ],
)
def test_invalid_json_units_are_rejected(bad, message):
    with pytest.raises(XliffError, match=message):
        from_json(bad)
