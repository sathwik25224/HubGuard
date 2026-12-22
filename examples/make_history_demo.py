"""Create a fresh synthetic Git fixture; never used by the history scanner."""

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

from hubgrard.discovery import _open_directory

WORKFLOW = """on: push
permissions: {{contents: {level}}}
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
"""


def create(output: str, count: int = 4):
    if not 4 <= count <= 1000:
        raise ValueError("Use 4 to 1,000 synthetic commits.")
    root = Path(output).absolute()
    parent = _open_directory(root.parent)
    try:
        os.mkdir(root.name, mode=0o700, dir_fd=parent)
    finally:
        os.close(parent)
    git = shutil.which("git", path=os.defpath)
    if not git:
        raise ValueError("System Git is unavailable.")
    environment = {
        "PATH": os.defpath,
        "LC_ALL": "C",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
        "GIT_AUTHOR_NAME": "Synthetic fixture",
        "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "Synthetic fixture",
        "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    }

    def run(*args):
        return (
            subprocess.check_output(
                [
                    git,
                    "-c",
                    "core.hooksPath=/dev/null",
                    "-c",
                    "commit.gpgSign=false",
                    "-C",
                    str(root),
                    *args,
                ],
                env=environment,
                stderr=subprocess.DEVNULL,
            )
            .decode()
            .strip()
        )  # nosec B603

    run("init", "-q", "-b", "main", "--template=")
    file = root / ".github/workflows/ci.yml"
    file.parent.mkdir(parents=True)
    commits = []
    for i in range(count):
        level = "read" if i in (0, count - 1) else "write"
        file.write_text(WORKFLOW.format(level=level))
        environment["GIT_AUTHOR_DATE"] = environment["GIT_COMMITTER_DATE"] = (
            f"{1700000000 + i} +0000"
        )
        run("add", "--", ".github/workflows/ci.yml")
        run("commit", "--allow-empty", "-qm", "Synthetic permission history")
        commits.append(run("rev-parse", "HEAD"))
    return {
        "commits": commits,
        "introduced_write": commits[1],
        "reduced_write": commits[-1],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        required=True,
        help="Fresh directory under an existing trusted parent.",
    )
    parser.add_argument("--commits", type=int, default=4)
    args = parser.parse_args()
    try:
        print(json.dumps(create(args.output, args.commits), indent=2))
    except (OSError, ValueError, subprocess.CalledProcessError):
        parser.exit(
            2,
            "Cannot create fixture; use a fresh safe directory, system Git and 4–1,000 commits.\n",
        )
