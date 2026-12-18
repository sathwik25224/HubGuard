"""Closed rule dispatch, without executable conditions or dynamic evaluation."""

import re

from ..analysis.permission_mapper import LEVEL_ORDER


def evaluate_rule(
    rule: dict,
    old: dict | None,
    new: dict,
    context_changed: bool,
    unknown_change: bool,
    full: bool,
) -> tuple[bool, str | None, str]:
    kind = rule["type"]
    scope = rule.get("scope")
    before = old["permissions"] if old else {}
    after = new["permissions"]
    match = introduced = False
    reason = "The selected configuration matches this policy rule; review declared access, not assumed runtime grants."
    if kind == "deny_write_all":
        match = new["declared_permissions"]["kind"] == "write-all"
        introduced = old is None or old["declared_permissions"]["kind"] != "write-all"
        scope = "*"
        reason = "Broad write-all was declared; this policy restricts that declaration."
    elif kind in {"sensitive_permission", "restrict_scope"}:
        level = after.get(scope, "unknown")
        wanted = rule["access"]
        match = (
            (level == wanted)
            if kind == "sensitive_permission"
            else LEVEL_ORDER.get(level, -1) > LEVEL_ORDER[wanted]
        )
        introduced = old is None or before.get(scope) != level or context_changed
        reason = "Selected scope access requires policy review. A legitimate capability is not proof of exploitation."
        if scope == "id-token":
            reason = "id-token write permits requesting an OIDC token; external trust determines cloud access."
    elif kind == "missing_explicit":
        match = new["permission_source"] == "default"
        introduced = old is None or old["permission_source"] != "default"
        reason = (
            "Neither job nor workflow establishes an explicit permission declaration."
        )
    elif kind == "unknown_permissions":
        match = "unknown" in after.values() or bool(new["unresolved"]) or unknown_change
        introduced = (
            old is None
            or before != after
            or old["unresolved"] != new["unresolved"]
            or context_changed
        )
        reason = "Unknown access, unsupported operations or an unknown transition require investigation."
    elif kind == "sensitive_trigger":
        match = rule["trigger"] in new["triggers"] and any(
            level == "write" for level in after.values()
        )
        introduced = (
            old is None
            or rule["trigger"] not in old["triggers"]
            or before != after
            or context_changed
        )
        reason = "The selected trigger/context coexists with write access. Review the trust boundary; the trigger alone does not prove danger."
    elif kind == "new_job_sensitive":
        match = any(level == "write" for level in after.values())
        introduced = old is None
        reason = "A write-capable job matches the selected new-job or full-repository review rule."
    elif kind == "mutable_action":

        def mutable(job):
            return {
                (e["action"], e["version"])
                for e in job["evidence"]
                if e["action"]
                and not e["action"].startswith("actions/")
                and not re.fullmatch(r"[0-9a-fA-F]{40}", e["version"] or "")
            }

        refs = mutable(new)
        match = bool(refs)
        introduced = bool(refs - (mutable(old) if old else set()))
        reason = "A third-party action uses a mutable or unverified reference; review its provenance."
    elif kind == "existing_findings":
        match = bool(new["findings"])
        introduced = bool(
            old
            and {f["id"] for f in old["findings"]} & {f["id"] for f in new["findings"]}
        )
        reason = "Scanner findings remain visible under this debt-review rule; finding changes separately identify new and existing debt."
    return match and (full or introduced), scope, reason
