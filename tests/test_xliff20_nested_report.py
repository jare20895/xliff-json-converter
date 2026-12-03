import json

import pytest
from sample_data import XLIFF, XLIFF_20

from xliff_json_converter.cli import main
from xliff_json_converter.xliff import XliffError, build, from_json, parse, report_markdown, to_json


def _rows(doc):
    return [(u.id, u.source, u.target, u.state, u.notes) for u in doc.units]


def test_parse_xliff_20_units_segments_notes_and_ph():
    doc = parse(XLIFF_20)
    assert (doc.version, doc.source_lang, doc.target_lang) == ("2.0", "en", "fr")
    assert _rows(doc) == [
        ("nav.home", "Home {ph:1}", "Accueil {ph:1}", "translated", ["Top bar"]),
        ("nav.back", "Back", None, None, []),
    ]


def test_xliff_20_round_trip_through_json():
    original = parse(XLIFF_20)
    data = to_json(original)
    assert data["xliff_version"] == "2.0"
    xml = build(from_json(data))
    assert 'xmlns="urn:oasis:names:tc:xliff:document:2.0"' in xml
    assert _rows(parse(xml)) == _rows(original)


def test_xliff_12_round_trip_keeps_version_in_json():
    original = parse(XLIFF)
    data = to_json(original)
    assert data["xliff_version"] == "1.2"
    assert _rows(parse(build(from_json(data)))) == _rows(original)


def test_trailing_placeholder_survives_pretty_printing():
    for version in ("1.2", "2.0"):
        doc = from_json({"units": {"u": {"source": "Open {ph:1}", "target": "{ph:1} öffnen"}}})
        again = parse(build(doc, version))
        assert (again.units[0].source, again.units[0].target) == ("Open {ph:1}", "{ph:1} öffnen")


def test_convert_between_versions():
    as_20 = parse(build(parse(XLIFF), "2.0"))
    assert as_20.version == "2.0"
    # 2.0 has no <x>, so {x:1} is written as <ph id="1"/>.
    assert as_20.units[0].source == "Hi {ph:1}!"
    back = parse(build(parse(XLIFF_20), "1.2"))
    assert back.version == "1.2"
    assert _rows(back) == _rows(parse(XLIFF_20))


def test_xliff_20_rejects_multiple_segments_and_unsupported_inline():
    two = XLIFF_20.replace(
        "</segment>\n    </unit>\n    <unit",
        "</segment><segment><source>x</source></segment>\n    </unit>\n    <unit",
        1,
    )
    with pytest.raises(XliffError, match="2 segments"):
        parse(two)
    with pytest.raises(XliffError, match="inline element <pc>"):
        parse(XLIFF_20.replace('<ph id="1"/></source>', '<pc id="1">b</pc></source>'))
    with pytest.raises(XliffError, match='duplicate unit id "nav.home"'):
        parse(XLIFF_20.replace('id="nav.back"', 'id="nav.home"'))


def test_nested_json_groups_dotted_ids_and_flattens_back():
    data = to_json(parse(XLIFF_20), nested=True)
    assert set(data["units"]) == {"nav"}
    assert data["units"]["nav"]["home"]["target"] == "Accueil {ph:1}"
    assert _rows(from_json(data)) == sorted(_rows(parse(XLIFF_20)))


def test_nested_json_reports_conflicting_ids():
    doc = from_json({"units": {"a": {"source": "x"}, "a.b": {"source": "y"}}})
    with pytest.raises(XliffError, match='conflicts with unit "a"'):
        to_json(doc, nested=True)
    with pytest.raises(XliffError, match="empty segment"):
        to_json(from_json({"units": {"a..b": {"source": "x"}}}), nested=True)


def test_unknown_json_xliff_version_is_rejected():
    with pytest.raises(XliffError, match="unsupported `xliff_version`"):
        from_json({"xliff_version": "3.0", "units": {}})


def test_markdown_report_lists_units_counts_and_escapes_pipes():
    doc = from_json(
        {
            "units": {
                "b": {"source": "A | B", "target": "C", "state": "final", "notes": ["n1", "n2"]},
                "a": {"source": "S"},
            }
        }
    )
    md = report_markdown(doc, title="T")
    assert md.startswith("# T\n")
    assert "- Units: 2" in md
    assert "- Missing targets: 1 (a)" in md
    assert "- States: (none): 1, final: 1" in md
    lines = md.splitlines()
    assert lines.index("| a |  | S | **missing** |  |") < lines.index("| b | final | A \\| B | C | n1; n2 |")


def test_cli_report_and_nested_and_version_flags(examples, tmp_path, capsys):
    assert main(["report", str(examples / "messages.xlf"), "--fail-on-missing"]) == 1
    out = capsys.readouterr()
    assert "| greet | translated | Hello, {x:1}! | Hallo, {x:1}! | Shown on the home page |" in out.out
    assert "unit cancel has no target" in out.err

    nested = tmp_path / "n.json"
    assert main(["to-json", str(examples / "messages-2.0.xlf"), "--nested", "--out", str(nested)]) == 0
    data = json.loads(nested.read_text(encoding="utf-8"))
    assert data["units"]["menu"]["file"]["open"]["notes"] == ["File menu entry"]

    back = tmp_path / "back.xlf"
    assert main(["to-xliff", str(nested), "--xliff-version", "1.2", "--out", str(back)]) == 0
    assert 'version="1.2"' in back.read_text(encoding="utf-8")
    assert [u.id for u in parse(back.read_text(encoding="utf-8")).units] == [
        "menu.file.close",
        "menu.file.open",
        "menu.help",
    ]
