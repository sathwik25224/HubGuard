import os

import pytest

from privguard.discovery import MAX_BYTES, discover


def test_only_direct_workflows_in_stable_order(workflow):
    root = workflow(name="z.yaml")
    workflow(name="a.yml")
    workflow(name="ignored.YML")
    workflow(name="ignored.txt")
    nested = root / ".github/workflows/nested"
    nested.mkdir()
    (nested / "nested.yml").write_text("not inspected")
    result = discover(root)
    assert [item.file for item in result.files] == [".github/workflows/a.yml", ".github/workflows/z.yaml"]
    assert result.discovered == result.attempted == 2
    assert not result.diagnostics


def test_missing_workflows(tmp_path):
    result = discover(tmp_path)
    assert result.discovered == 0
    assert result.diagnostics == []


def test_missing_target(tmp_path):
    assert discover(tmp_path / "absent").diagnostics[0].code == "invalid_target"


def test_target_is_file(tmp_path):
    target = tmp_path / "file"
    target.touch()
    assert discover(target).diagnostics[0].code == "invalid_target"


@pytest.mark.parametrize("component", ["root", "ancestor", ".github", "workflows", "file", "broken"])
def test_symlinks_refused(tmp_path, component):
    real = tmp_path / "real"
    directory = real / ".github/workflows"
    directory.mkdir(parents=True)
    (directory / "ci.yml").write_text("on: push\njobs: {build: {}}")
    target = real
    if component == "root":
        target = tmp_path / "link"
        target.symlink_to(real, target_is_directory=True)
    elif component == "ancestor":
        link = tmp_path / "link"
        link.symlink_to(tmp_path, target_is_directory=True)
        target = link / "real"
    elif component == ".github":
        moved = real / "moved"
        (real / ".github").rename(moved)
        (real / ".github").symlink_to(moved, target_is_directory=True)
    elif component == "workflows":
        moved = real / "moved"
        directory.rename(moved)
        directory.symlink_to(moved, target_is_directory=True)
    else:
        (directory / "ci.yml").unlink()
        outside = tmp_path / "outside"
        if component == "file":
            outside.write_text("must not read")
        (directory / "ci.yml").symlink_to(outside)
    result = discover(target)
    assert result.files == []
    assert result.diagnostics


def test_symlink_before_parent_component_is_not_normalized_away(tmp_path):
    target = tmp_path / "real"
    target.mkdir()
    link = tmp_path / "link"
    link.symlink_to(target, target_is_directory=True)
    result = discover(link / ".." / "real")
    assert result.diagnostics[0].code == "invalid_target"


@pytest.mark.parametrize("kind", ["directory", "fifo"])
def test_nonregular_workflow_refused(tmp_path, kind):
    directory = tmp_path / ".github/workflows"
    directory.mkdir(parents=True)
    target = directory / "ci.yml"
    if kind == "directory":
        target.mkdir()
    else:
        os.mkfifo(target)
    result = discover(tmp_path)
    assert result.files == []
    assert result.diagnostics[0].code == "nonregular_file"


def test_oversized_file_rejected_before_read(workflow, monkeypatch):
    root = workflow(b"#" * (MAX_BYTES + 1))
    def forbidden(*args):
        pytest.fail("Oversized file must not be read")
    monkeypatch.setattr(os, "read", forbidden)
    result = discover(root)
    assert result.diagnostics[0].code == "file_size_limit"


def test_exact_byte_limit_allowed(workflow):
    result = discover(workflow(b"#" * MAX_BYTES))
    assert len(result.files[0].content) == MAX_BYTES


def test_file_count_cap_is_stable(workflow):
    for index in reversed(range(102)):
        root = workflow(name=f"{index:03d}.yml")
    result = discover(root)
    assert result.discovered == 102
    assert result.attempted == len(result.files) == 100
    assert result.skipped == 2
    assert result.files[-1].file.endswith("099.yml")
    assert result.diagnostics[0].code == "file_count_limit"


def test_read_error_is_structured(workflow, monkeypatch):
    root = workflow()
    original = os.open
    def deny(path, *args, **kwargs):
        if path == "ci.yml":
            raise PermissionError("sensitive raw system message")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(os, "open", deny)
    result = discover(root)
    assert result.diagnostics[0].code == "file_read_error"
    assert "sensitive" not in repr(result)


@pytest.mark.parametrize("replacement", ["symlink", "fifo", "regular"])
def test_replacement_between_stat_and_open_is_refused(workflow, tmp_path, monkeypatch, replacement):
    root = workflow()
    target = root / ".github/workflows/ci.yml"
    outside = tmp_path / "outside"
    outside.write_text("must not read")
    original = os.open
    def swap(path, *args, **kwargs):
        if path == "ci.yml":
            target.rename(target.with_suffix(".saved"))
            if replacement == "symlink":
                target.symlink_to(outside)
            elif replacement == "fifo":
                os.mkfifo(target)
            else:
                target.write_text("new content")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(os, "open", swap)
    result = discover(root)
    assert result.files == []
    assert result.diagnostics[0].code in {"file_read_error", "nonregular_file", "file_changed"}


def test_file_change_during_read_is_refused(workflow, monkeypatch):
    root = workflow()
    target = root / ".github/workflows/ci.yml"
    original = os.read
    def change(fd, size):
        data = original(fd, size)
        if data:
            with target.open("ab") as handle:
                handle.write(b" ")
        return data
    # Change only on the first read so the test itself remains bounded.
    used = False
    def once(fd, size):
        nonlocal used
        if not used:
            used = True
            return change(fd, size)
        return original(fd, size)
    monkeypatch.setattr(os, "read", once)
    result = discover(root)
    assert result.diagnostics[0].code == "file_changed"


def test_invalid_nul_target_does_not_traceback():
    assert discover("invalid\x00path").diagnostics[0].code == "invalid_target"
