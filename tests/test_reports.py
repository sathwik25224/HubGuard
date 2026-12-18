import json

import pytest
from test_permission_diff import pair, yaml

from hubgrard.models import InputError
from hubgrard.reporting.comparison_report import review
from hubgrard.reporting.json_report import render_review_json
from hubgrard.reporting.output import write_reports
from hubgrard.reporting.terminal_report import render_terminal


def test_stable_machine_report_and_no_private_values(tmp_path):
    text = yaml("{contents: read}").replace(
        "on: push", "on: {push: {branches: [PRIVATE_BRANCH]}}"
    )
    pair(tmp_path, text, text)
    a = review(str(tmp_path / "base"), str(tmp_path / "head"))
    b = review(str(tmp_path / "base"), str(tmp_path / "head"))
    output = render_review_json(a)
    assert output == render_review_json(b)
    assert json.loads(output)["decision"] == "PASS"
    assert str(tmp_path) not in output and "PRIVATE_BRANCH" not in output
    assert "Runtime" not in render_terminal(a) or "unknown" in render_terminal(a)


def test_output_exclusive_and_outside_targets(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    out = tmp_path / "reports/review.json"
    write_reports({str(out): "{}"}, [str(target)])
    with pytest.raises(InputError):
        write_reports({str(out): "changed"}, [str(target)])
    assert out.read_text() == "{}"
    with pytest.raises(InputError):
        write_reports({str(target / "new/report.json"): "{}"}, [str(target)])
    assert not (target / "new").exists()


def test_output_symlink_and_traversal(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    link.symlink_to(target, target_is_directory=True)
    with pytest.raises(InputError):
        write_reports({str(link / "x.json"): "{}"}, [str(target)])
    external = tmp_path / "external"
    external.mkdir()
    with pytest.raises(InputError):
        write_reports({str(external / "../target/x.json"): "{}"}, [str(target)])
    output = external / "symlink.json"
    output.symlink_to(target / "no.json")
    with pytest.raises(InputError):
        write_reports({str(output): "{}"}, [str(target)])
    assert not (target / "no.json").exists()


def test_bundle_preflight_preserves_existing(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    first = tmp_path / "new.json"
    second = tmp_path / "existing.html"
    second.write_text("original")
    with pytest.raises(InputError):
        write_reports({str(first): "{}", str(second): "new"}, [str(target)])
    assert not first.exists() and second.read_text() == "original"


def test_empty_repositories_explicit_status(tmp_path):
    base = tmp_path / "base"
    head = tmp_path / "head"
    base.mkdir()
    head.mkdir()
    result = review(str(base), str(head))
    assert result["decision"] == "PASS"
    assert result["head"]["source_status"] == "no_workflows"
    assert result["summary"]["jobs_analyzed"] == 0
