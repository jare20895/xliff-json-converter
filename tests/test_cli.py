import json

from sample_data import XLIFF

from xliff_json_converter.cli import main


def test_to_json_example_and_missing_targets_warning(examples, tmp_path, capsys):
    out = tmp_path / "m.json"
    assert main(["to-json", str(examples / "messages.xlf"), "--out", str(out), "--fail-on-missing"]) == 1
    data = json.loads(out.read_text())
    assert data["units"]["greet"]["target"] == "Hallo, {x:1}!"
    assert "unit cancel has no target" in capsys.readouterr().err


def test_empty_target_counts_as_missing(examples, tmp_path, capsys):
    main(["to-json", str(examples / "messages.xlf"), "--out", str(tmp_path / "m.json")])
    assert "unit delete has no target" in capsys.readouterr().err


def test_to_xliff_from_json_round_trips_through_cli(tmp_path):
    src = tmp_path / "in.xlf"
    src.write_text(XLIFF, encoding="utf-8")
    mid = tmp_path / "mid.json"
    back = tmp_path / "out.xlf"
    assert main(["to-json", str(src), "--out", str(mid)]) == 0
    assert main(["to-xliff", str(mid), "--out", str(back)]) == 0
    assert 'state="translated"' in back.read_text(encoding="utf-8")
    assert "<note>Greeting</note>" in back.read_text(encoding="utf-8")


def test_invalid_input_exits_two(examples, capsys):
    assert main(["to-json", str(examples / "invalid.xlf")]) == 2
    assert "only XLIFF 1.2" in capsys.readouterr().err


def test_missing_file_exits_two(tmp_path, capsys):
    assert main(["to-json", str(tmp_path / "nope.xlf")]) == 2
