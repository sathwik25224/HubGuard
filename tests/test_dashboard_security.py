import base64
import hashlib
import re
from html.parser import HTMLParser

from test_permission_diff import pair, yaml

from hubgrard.reporting.comparison_report import review
from hubgrard.reporting.html_report import render_html


class Inspector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.attributes = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attributes.extend(attrs)


def test_malicious_filename_policy_and_controls_are_escaped(tmp_path):
    pair(tmp_path, yaml("{}"), yaml("write-all"))
    path = tmp_path / "head/.github/workflows/ci.yml"
    path.rename(path.with_name('evil<img onerror="alert(1)">\x1b\u202e.yml'))
    result = review(str(tmp_path / "base"), str(tmp_path / "head"))
    result["policy"]["name"] = "<script>alert(1)</script>"
    html = render_html(result)
    parser = Inspector()
    parser.feed(html)
    assert not {"script", "img", "iframe", "object", "svg"} & set(parser.tags)
    assert not any(key.startswith("on") for key, _ in parser.attributes)
    assert "&lt;img" in html and "&lt;script&gt;" in html
    assert "\x1b" not in html and "\u202e" not in html
    assert "\\u001b" in html and "\\u202e" in html
    assert all(
        value.startswith("#")
        for key, value in parser.attributes
        if key in {"src", "href"}
    )


def test_csp_matches_css_and_no_remote_dependencies(tmp_path):
    pair(tmp_path, yaml("{contents: read}"), yaml("{contents: write}"))
    report = review(str(tmp_path / "base"), str(tmp_path / "head"))
    html = render_html(report)
    css = re.search(r"<style>(.*?)</style>", html, re.S).group(1)
    digest = base64.b64encode(hashlib.sha256(css.encode()).digest()).decode()
    assert "style-src 'sha256-" + digest + "'" in html
    assert "default-src 'none'" in html and "script-src 'none'" in html
    assert "@media(max-width:760px)" in css
    assert "overflow:auto" in css
    assert "REVIEW REQUIRED" in html and "HIGH" in html
    assert "PG002" in html and "Newly introduced" in html
    assert html == render_html(report)


def test_empty_and_large_dashboards(tmp_path):
    base = tmp_path / "base"
    head = tmp_path / "head"
    base.mkdir()
    head.mkdir()
    empty = render_html(review(str(base), str(head)))
    assert "No analyzed jobs" in empty and "No policy results" not in empty
    directory = head / ".github/workflows"
    directory.mkdir(parents=True)
    jobs = "".join(
        f"  job_{i}:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
        for i in range(150)
    )
    (directory / "ci.yml").write_text(
        "on: push\npermissions: write-all\njobs:\n" + jobs
    )
    report = review(str(base), str(head))
    html = render_html(report)
    assert report["summary"]["jobs_analyzed"] == 150
    assert "job_149" in html and "BLOCKED" in html


def test_improvement_counts(tmp_path):
    pair(tmp_path, yaml("write-all"), yaml("{contents: read}"))
    report = review(str(tmp_path / "base"), str(tmp_path / "head"))
    html = render_html(report)
    assert report["summary"]["resolved_findings"] == 1
    assert "1 resolved findings" in html
    assert "contents: write → read" in html
