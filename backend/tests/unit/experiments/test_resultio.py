"""Result files that fit the repository's file-size limit: split, rounded, and read back whole."""

import json
from pathlib import Path

import pytest
from training.experiments import resultio
from training.experiments.resultio import compact, read_results, write_split

pytestmark = pytest.mark.unit


def test_floats_are_rounded_to_six_significant_digits_recursively() -> None:
    assert compact({"a": [1.23456789, {"b": 0.000123456789}], "c": 7, "d": "x"}) == {
        "a": [1.23457, {"b": 0.000123457}],
        "c": 7,
        "d": "x",
    }


def test_a_small_result_is_one_part_and_reads_back(tmp_path: Path) -> None:
    paths = write_split(tmp_path / "frontier_t", {"git_sha": "abc"}, {"k1": {"x": 0.5}, "k2": {"x": 0.25}})
    assert [p.name for p in paths] == ["frontier_t.1.json"]
    provenance, results = read_results(tmp_path / "frontier_t")
    assert provenance == {"git_sha": "abc"}
    assert results == {"k1": {"x": 0.5}, "k2": {"x": 0.25}}


def test_a_large_result_is_split_into_numbered_parts_each_under_the_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(resultio, "MAX_BYTES", 600)
    results = {f"key{i:02d}": {"values": [0.123456789 * j for j in range(12)]} for i in range(10)}
    paths = write_split(tmp_path / "calibration_t", {"seed": 1}, results)
    assert len(paths) > 1
    assert all(p.stat().st_size <= 600 for p in paths)
    _, back = read_results(tmp_path / "calibration_t")
    assert back == compact(results)


def test_rewriting_removes_the_old_parts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(resultio, "MAX_BYTES", 400)
    many = {f"k{i}": {"v": [1.5] * 20} for i in range(8)}
    write_split(tmp_path / "x", {}, many)
    write_split(tmp_path / "x", {}, {"only": {"v": 1.0}})
    assert sorted(p.name for p in tmp_path.glob("x.*.json")) == ["x.1.json"]


def test_one_key_larger_than_the_limit_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(resultio, "MAX_BYTES", 200)
    with pytest.raises(ValueError, match="alone"):
        write_split(tmp_path / "x", {}, {"big": {"v": [1.5] * 200}})


def test_a_single_unsplit_file_is_read_too(tmp_path: Path) -> None:
    (tmp_path / "frontier_old.json").write_text(
        json.dumps({"provenance": {"p": 1}, "results": {"a": 1}}), encoding="utf-8"
    )
    assert read_results(tmp_path / "frontier_old") == ({"p": 1}, {"a": 1})
