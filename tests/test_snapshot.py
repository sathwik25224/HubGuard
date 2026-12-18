import copy
import json

import pytest

from hubgrard.comparison.snapshot import (
    build_snapshot,
    decode_snapshot,
    validate_snapshot,
)
from hubgrard.models import InputError


def test_snapshot_contract_and_private_values(workflow):
    root = workflow(
        "on: {push: {branches: [PRIVATE_BRANCH]}}\npermissions: {}\njobs:\n  build:\n    runs-on: PRIVATE_RUNNER\n    environment: PRIVATE_ENV\n    env: {TOKEN: PRIVATE_VALUE}\n    steps:\n      - run: PRIVATE_COMMAND\n"
    )
    snapshot = build_snapshot(str(root))
    raw = json.dumps(snapshot.to_dict())
    for secret in [
        "PRIVATE_BRANCH",
        "PRIVATE_RUNNER",
        "PRIVATE_ENV",
        "PRIVATE_VALUE",
        "PRIVATE_COMMAND",
        str(root),
    ]:
        assert secret not in raw
    assert decode_snapshot(raw.encode()) == snapshot.data


@pytest.mark.parametrize(
    "mutation",
    [
        lambda d: d.update(extra=True),
        lambda d: d.update(schema_version="9"),
        lambda d: d["workflows"][0].update(path="../escape.yml"),
        lambda d: d["workflows"][0]["jobs"][0]["permissions"].update(
            {"id-token": "read"}
        ),
    ],
)
def test_invalid_snapshot_schema(fixture_root, mutation):
    data = copy.deepcopy(build_snapshot(str(fixture_root / "checkout_only")).data)
    mutation(data)
    with pytest.raises(InputError):
        validate_snapshot(data)


def test_bounded_snapshot_json():
    with pytest.raises(InputError):
        decode_snapshot(b"[" * 33 + b"]" * 33)
    with pytest.raises(InputError):
        decode_snapshot(b'{"schema_version":"1","schema_version":"1"}')


def test_snapshot_identity_and_compatibility(fixture_root):
    from hubgrard.comparison.change_classifier import compare_snapshots

    a = build_snapshot(str(fixture_root / "checkout_only"))
    b = copy.deepcopy(a)
    b.data["catalog_version"] = "different"
    with pytest.raises(InputError, match="same scanner"):
        compare_snapshots(a, b)
    b = copy.deepcopy(a)
    b.data["workflows"][0]["workflow_id"] = ".github/workflows/other.yml"
    with pytest.raises(InputError, match="identifier"):
        validate_snapshot(b.data)
