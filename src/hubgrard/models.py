"""Serializable report types. No target content other than review metadata is stored."""

from dataclasses import asdict, dataclass, field
from typing import Any

from . import __version__

SCHEMA_VERSION = "1.0"
LIMITATIONS = (
    "Declarations only; runtime access is unknown and is never inferred from triggers.",
    "Repository, organization and enterprise settings, fork restrictions and actor context are not inspected.",
    "Reusable workflows, actions, expressions and cloud trust policies are not resolved or executed.",
    "Only configurable permission scopes are modeled; implicit platform access is not asserted.",
    "id-token: write allows requesting an OIDC token; it does not establish cloud access.",
    "This is a permission review, not full GitHub Actions schema validation or a safety certification.",
)


@dataclass(frozen=True)
class Location:
    line: int
    column: int


@dataclass(frozen=True)
class Diagnostic:
    code: str
    message: str
    file: str | None = None
    job_id: str | None = None
    scope: str | None = None
    source_location: Location | None = None


class InputError(Exception):
    """Only fixed, trusted messages belong here; never include parser exception text."""

    def __init__(self, code: str, message: str, location: Location | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.location = location


@dataclass(frozen=True)
class ScopeDeclaration:
    scope: str
    declared_level: str | None
    supported: bool
    source_location: Location | None


@dataclass
class PermissionBlock:
    kind: str
    source_location: Location | None = None
    declarations: list[ScopeDeclaration] = field(default_factory=list)
    valid: bool = True


@dataclass(frozen=True)
class Permission:
    scope: str
    declared_level: str | None
    supported: bool
    derivation: str
    source_location: Location | None


@dataclass(frozen=True)
class Finding:
    file: str
    job_id: str
    triggers: list[str]
    scope: str
    declared_level: str
    source_location: Location | None
    permission_source: str
    rule_id: str
    severity: str
    category: str
    reason: str
    limitations: tuple[str, ...] = LIMITATIONS


@dataclass
class JobReport:
    file: str
    job_id: str
    triggers: list[str]
    source_location: Location
    job_permissions: PermissionBlock
    permission_source: str
    permissions: list[Permission]
    findings: list[Finding]
    assessment: str
    runtime_access: str = "unknown"
    limitations: tuple[str, ...] = LIMITATIONS


@dataclass
class WorkflowReport:
    file: str
    triggers: list[str]
    workflow_permissions: PermissionBlock
    job_count: int


@dataclass
class Report:
    schema_version: str = SCHEMA_VERSION
    scanner_version: str = __version__
    scan_status: str = "complete"
    runtime_access: str = "unknown"
    files_discovered: int = 0
    files_attempted: int = 0
    files_parsed: int = 0
    files_skipped: int = 0
    workflows: list[WorkflowReport] = field(default_factory=list)
    jobs: list[JobReport] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    limitations: tuple[str, ...] = LIMITATIONS

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["summary"] = {
            "jobs": len(self.jobs),
            "findings": sum(len(job.findings) for job in self.jobs),
            "diagnostics": len(self.diagnostics),
        }
        return result


@dataclass(frozen=True)
class Evidence:
    kind: str
    operation: str
    source_location: Location
    action: str | None = None
    version: str | None = None
    supported: bool = False
    candidate_permissions: dict[str, str] = field(default_factory=dict)
    conditions_satisfied: bool = False
    issues: tuple[str, ...] = ()
    token_reference: bool = False
    conditional_permissions: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class JobContext:
    evidence: list[Evidence]
    operations: list[str]
    confidence: str
    unresolved: list[str]
    checkout_only: bool
    conditional: bool
    deployment_environment: bool
    reusable_workflow: bool
    token_reference: bool
    custom_shell: bool
    reusable_reference: str | None = None


@dataclass(frozen=True)
class PermissionAdvice:
    scope: str
    declared_level: str | None
    candidate_level: str | None
    status: str


@dataclass
class Recommendation:
    status: str
    candidate_permissions: dict[str, str]
    permission_analysis: list[PermissionAdvice]
    reason: str
    assumptions: tuple[str, ...]
    manual_review_required: bool
    patch_eligible: bool
