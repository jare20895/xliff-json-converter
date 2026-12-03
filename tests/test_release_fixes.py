"""Regression tests for defects fixed before the public release."""

import json

import pytest
from sample_data import XLIFF_20

from xliff_json_converter.cli import main
from xliff_json_converter.xliff import XliffError, build, from_json, parse, to_json

V12 = '<xliff xmlns="urn:oasis:names:tc:xliff:document:1.2" version="1.2">{}</xliff>'
FILE = '<file source-language="en" target-language="{lang}" datatype="plaintext" original="{name}"><body>{body}</body></file>'


def _unit(uid, source, target=None):
    tgt = "" if target is None else f"<target>{target}</target>"
    return f'<trans-unit id="{uid}"><source>{source}</source>{tgt}</trans-unit>'


def _rows(doc):
    return [(u.id, u.source, u.target, u.state, u.notes) for u in doc.units]


def test_xliff_12_reads_every_file_element():
    doc = parse(
        V12.format(
            FILE.format(lang="de", name="a", body=_unit("a1", "A", "A"))
            + FILE.format(lang="de", name="b", body=_unit("b1", "B", "B"))
        )
    )
    assert [u.id for u in doc.units] == ["a1", "b1"]


def test_xliff_12_files_with_different_languages_are_rejected():
    xml = V12.format(
        FILE.format(lang="de", name="a", body=_unit("a1", "A"))
        + FILE.format(lang="fr", name="b", body=_unit("b1", "B"))
    )
    with pytest.raises(XliffError, match="different languages"):
        parse(xml)


def test_xliff_12_duplicate_ids_across_files_are_rejected():
    xml = V12.format(
        FILE.format(lang="de", name="a", body=_unit("u", "A"))
        + FILE.format(lang="de", name="b", body=_unit("u", "B"))
    )
    with pytest.raises(XliffError, match='duplicate trans-unit id "u"'):
        parse(xml)


def test_xliff_20_ignorable_is_rejected_not_dropped():
    xml = XLIFF_20.replace(
        "</segment>\n    </unit>", "</segment><ignorable><source> </source></ignorable>\n    </unit>", 1
    )
    with pytest.raises(XliffError, match="<ignorable>"):
        parse(xml)


def test_state_without_target_survives_xliff_12():
    doc = from_json({"xliff_version": "2.0", "units": {"u": {"source": "Help", "state": "initial"}}})
    again = parse(build(doc, "1.2"))
    assert (again.units[0].target, again.units[0].state) == ("", "initial")
    # Still counted as missing: an empty target is a missing target.
    assert not again.units[0].target


def test_nested_id_segment_named_source_round_trips():
    doc = from_json({"units": {"a.source": {"source": "A"}, "a.b": {"source": "B"}}})
    data = json.loads(json.dumps(to_json(doc, nested=True)))
    assert data["units"]["a"]["source"]["source"] == "A"
    assert sorted(_rows(from_json(data))) == sorted(_rows(doc))


def test_malformed_unit_with_non_string_source_still_errors():
    with pytest.raises(XliffError, match="needs a string `source`"):
        from_json({"units": {"u": {"source": 5}}})


def test_flat_and_nested_duplicate_ids_are_rejected():
    with pytest.raises(XliffError, match='"a.b" appears more than once'):
        from_json({"units": {"a.b": {"source": "flat"}, "a": {"b": {"source": "nested"}}}})


@pytest.mark.parametrize(
    "text",
    ["Use {ph:name} here", "{x:1}", "a \\{ph:1} b", "C:\\", "end \\\\"],
)
def test_literal_token_shaped_text_round_trips(text):
    xml = V12.format(FILE.format(lang="de", name="a", body=_unit("u", text, text + '<ph id="1"/>')))
    doc = parse(xml)
    again = parse(build(from_json(json.loads(json.dumps(to_json(doc))))))
    assert (again.units[0].source, again.units[0].target) == (doc.units[0].source, doc.units[0].target)
    out = build(doc)
    assert out.count("<ph ") == 1


def test_literal_token_is_escaped_in_json_and_real_token_is_not():
    doc = parse(V12.format(FILE.format(lang="de", name="a", body=_unit("u", 'Use {ph:name} <ph id="1"/>'))))
    assert doc.units[0].source == "Use \\{ph:name} {ph:1}"
    xml = build(from_json({"units": {"u": {"source": "Use \\{ph:name} {ph:1}"}}}))
    assert '<source>Use {ph:name} <ph id="1" /></source>' in xml


def test_backslash_before_real_placeholder_round_trips():
    doc = parse(V12.format(FILE.format(lang="de", name="a", body=_unit("u", 'C:\\<ph id="1"/>'))))
    assert doc.units[0].source == "C:\\\\{ph:1}"
    again = parse(build(doc))
    assert again.units[0].source == doc.units[0].source


def test_placeholder_with_content_is_rejected_not_dropped():
    xml = V12.format(FILE.format(lang="de", name="a", body=_unit("u", 'Hi <ph id="1">&lt;b&gt;</ph>')))
    with pytest.raises(XliffError, match="has content"):
        parse(xml)


def test_placeholder_id_with_closing_brace_is_rejected():
    xml = V12.format(FILE.format(lang="de", name="a", body=_unit("u", 'Hi <x id="a}b"/>')))
    with pytest.raises(XliffError, match="cannot be written as a token"):
        parse(xml)


@pytest.mark.parametrize(
    "bad, message",
    [
        ({"units": {"u": {"source": "a", "state": 5}}}, "`state` must be a string"),
        ({"target_language": 7, "units": {}}, "`target_language` must be a string or null"),
        ({"source_language": ["en"], "units": {}}, "`source_language` must be a string or null"),
        ({"units": {"u": {"source": "a\u0001b"}}}, "XML cannot hold"),
        ({"units": {"u": {"source": "a", "notes": ["\ud800"]}}}, "XML cannot hold"),
        ({"units": {"": {"source": "a"}}}, "empty id"),
    ],
)
def test_json_values_that_cannot_be_written_are_rejected(bad, message):
    with pytest.raises(XliffError, match=message):
        from_json(bad)


def test_null_source_language_is_written_empty():
    doc = from_json({"source_language": None, "units": {"u": {"source": "a"}}})
    assert doc.source_lang == ""


def test_cli_rejects_bad_json_values_with_exit_two(tmp_path, capsys):
    src = tmp_path / "bad.json"
    src.write_text('{"units": {"u": {"source": "a", "state": 5}}}', encoding="utf-8")
    assert main(["to-xliff", str(src)]) == 2
    assert "`state` must be a string" in capsys.readouterr().err


def test_unwritable_out_exits_two_with_message(examples, tmp_path, capsys):
    out = tmp_path / "missing-dir" / "x.json"
    assert main(["to-json", str(examples / "messages.xlf"), "--out", str(out)]) == 2
    err = capsys.readouterr().err
    assert "cannot write" in err and "Traceback" not in err
    assert not out.exists()
