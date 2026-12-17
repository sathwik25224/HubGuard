from hubgrard.remediation.patch_generator import generate_patch

BASE = b"on: push\npermissions: write-all\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"


def test_isolated_preview():
    original = BASE + b"  sibling:\n    steps:\n      - run: NEVER_ECHO_ME\n"
    patch = generate_patch(original, "build")
    assert patch and "+    permissions:" in patch.diff
    assert "NEVER_ECHO_ME" not in patch.diff and "uses:" not in patch.diff
    assert "contents: read" in patch.diff


def test_replaces_job_permission():
    original = BASE.replace(
        b"    runs-on:", b"    permissions: write-all\n    runs-on:"
    )
    patch = generate_patch(original, "build")
    assert patch and "-    permissions: write-all" in patch.diff


def test_ambiguous_no_preview():
    assert (
        generate_patch(
            BASE.replace(b"actions/checkout@v4", b"unknown/action@v1"), "build"
        )
        is None
    )
    assert (
        generate_patch(
            BASE.replace(
                b"    runs-on:",
                b"    permissions: write-all # keep comment\n    runs-on:",
            ),
            "build",
        )
        is None
    )


def test_preserves_comments_and_crlf():
    original = BASE.replace(
        b"    steps:", b"    # keep this comment\n    steps:"
    ).replace(b"\n", b"\r\n")
    patch = generate_patch(original, "build")
    assert patch and "comment" not in patch.diff and "\r\n" in patch.diff


def test_mapping_replacement_and_bom():
    original = b"\xef\xbb\xbf" + BASE.replace(
        b"    runs-on:",
        b"    permissions:\n      contents: write\n      issues: write\n    runs-on:",
    )
    patch = generate_patch(original, "build")
    assert patch and "-      issues: write" in patch.diff


def test_flow_style_and_missing_newline_refused():
    assert (
        generate_patch(
            b"on: push\npermissions: write-all\njobs: {build: {steps: []}}\n", "build"
        )
        is None
    )
    assert generate_patch(BASE.rstrip(), "build") is None


def test_missing_runner_is_ambiguous():
    assert (
        generate_patch(BASE.replace(b"    runs-on: ubuntu-latest\n", b""), "build")
        is None
    )
