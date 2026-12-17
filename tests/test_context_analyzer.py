import pytest

from hubgrard.analysis.context_analyzer import analyze_context
from hubgrard.parser import parse_yaml


def context(body, prefix=""):
    return analyze_context(
        parse_yaml(("on: push\n" + prefix + "jobs:\n  build:\n" + body).encode()),
        "build",
    )


def test_checkout():
    result = context(
        "    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
    )
    assert result.checkout_only and result.confidence == "high"
    assert result.operations == ["repository_checkout"]


@pytest.mark.parametrize(
    "body,operation",
    [
        ("    steps:\n      - run: python -m pytest\n", "testing"),
        ("    steps:\n      - run: gh release create\n", "release_management"),
        ("    steps:\n      - run: npm publish\n", "package_publishing"),
        ("    steps:\n      - run: ruff check .\n", "linting"),
        ("    steps:\n      - run: make build\n", "building"),
        ("    steps:\n      - run: gh issue list\n", "issue_management"),
        ("    steps:\n      - run: gh pr list\n", "pull_request_management"),
        (
            "    environment: production\n    steps:\n      - run: deploy\n",
            "deployment",
        ),
    ],
)
def test_shell_inference(body, operation):
    c = context(body)
    assert operation in c.operations
    assert c.confidence == "low" and c.custom_shell and not c.checkout_only


@pytest.mark.parametrize(
    "extra",
    [
        "if: success()",
        "with: {token: secret}",
        "with: {repository: other/repo}",
        'with: {ref: "${{ github.ref }}"}',
        "env: {TOKEN: secret}",
    ],
)
def test_ambiguous_checkout(extra):
    c = context(
        "    steps:\n      - uses: actions/checkout@v4\n        " + extra + "\n"
    )
    assert not c.checkout_only and c.confidence != "high"


def test_reusable():
    c = context("    uses: owner/repo/.github/workflows/test.yml@v1\n")
    assert c.reusable_workflow and "reusable_workflow" in c.unresolved


def test_unknown():
    c = context("    steps:\n      - uses: other/action@v1\n")
    assert c.confidence == "low" and c.operations == ["unknown_operations"]


def test_job_condition_has_medium_confidence():
    c = context(
        "    runs-on: ubuntu-latest\n    if: success()\n    steps:\n      - uses: actions/checkout@v4\n"
    )
    assert c.confidence == "medium" and c.conditional and not c.checkout_only


def test_reusable_reference_is_metadata_only():
    c = context("    uses: owner/repo/.github/workflows/test.yml@v1\n")
    assert c.reusable_reference == "owner/repo/.github/workflows/test.yml@v1"


def test_token_reference_and_global_environment():
    c = context(
        "    steps:\n      - run: echo ${{ secrets.SYNTHETIC }}\n",
        prefix="env: {PRIVATE: HIDDEN}\n",
    )
    assert c.token_reference and c.confidence == "low"


def test_dynamic_runner_and_unknown_configuration():
    c = context(
        '    runs-on: "${{ matrix.os }}"\n    container: image\n    steps:\n      - uses: actions/checkout@v4\n'
    )
    assert c.confidence == "low" and not c.checkout_only


def test_bracket_token_reference_is_detected_without_values():
    c = context('    steps:\n      - run: echo ${{ github["token"] }}\n')
    assert c.token_reference
