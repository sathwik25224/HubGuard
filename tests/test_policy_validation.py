import copy
import json

import pytest

from hubgrard.models import InputError
from hubgrard.policy.loader import load_policy, validate_policy
from hubgrard.policy.schema import decode_bounded


@pytest.mark.parametrize("name", ["default", "strict", "development"])
def test_packaged_policy_matches_example(name):
    assert load_policy(name) == load_policy("policies/" + name + ".json")


@pytest.mark.parametrize(
    "change",
    [
        "unknown",
        "duplicate",
        "operator",
        "scope",
        "access",
        "extra_selector",
        "version",
        "wrong_type",
    ],
)
def test_reject_invalid_policy(change):
    policy = copy.deepcopy(load_policy())
    rule = policy["rules"][1]
    if change == "unknown":
        policy["unexpected"] = True
    elif change == "duplicate":
        policy["rules"].append(copy.deepcopy(rule))
    elif change == "operator":
        rule["operator"] = "execute"
    elif change == "scope":
        rule["scope"] = "invented"
    elif change == "access":
        rule.update(scope="id-token", access="read")
    elif change == "extra_selector":
        rule["trigger"] = "push"
    elif change == "version":
        policy["schema_version"] = "2.0"
    elif change == "wrong_type":
        rule["enabled"] = 1
    with pytest.raises(InputError):
        validate_policy(policy)


@pytest.mark.parametrize(
    "content",
    [b'{"x":1,"x":2}', b'{"x":NaN}', b"[" * 17 + b"]" * 17, b" " * 65537, b"\xff"],
)
def test_bounded_policy_decoder(content):
    with pytest.raises(InputError):
        decode_bounded(content)


def test_head_policy_and_symlinks_refused(tmp_path):
    head = tmp_path / "head"
    head.mkdir()
    path = head / "policy.json"
    path.write_text(json.dumps(load_policy()))
    with pytest.raises(InputError, match="outside"):
        load_policy(str(path), head=str(head))
    alias = tmp_path / "alias"
    alias.symlink_to(head, target_is_directory=True)
    with pytest.raises(InputError):
        load_policy(str(alias / "policy.json"))
    assert (
        load_policy(str(path))["schema_version"] == "1.0"
    )  # Explicit single-repository policy.
