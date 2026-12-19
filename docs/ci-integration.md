# CI integration (documentation only)

No live GitHub workflow is enabled by this milestone. The following example is
for a trusted runner that already has independently obtained BASE and HEAD local
snapshots and a reviewed Hubgrard installation. It does not fetch or execute
repository code. Scanner code, policy and dependencies must come from a trusted
release/job configuration, never from the proposed change.

1. Export the known reviewed BASE and proposed HEAD revisions using trusted CI
   orchestration. Disable submodules, hooks and executable checkout filters. Do
   not run either snapshot's workflows, install scripts or dependencies.
2. Install a reviewed Hubgrard wheel and its locked dependencies in a separate
   environment. Verify its provenance using your organization's release process.
3. Provide a separately reviewed policy outside HEAD. Mount snapshots read-only;
   provide a distinct writable artifact directory.
4. Run the comparison without GitHub credentials, deployment secrets or write
   permissions. Avoid privileged pull-request execution.
5. Store the reports even on exit 1/2, and propagate the scanner exit code to CI.

Non-executing shell illustration (paths are placeholders to be supplied by the
trusted runner):

```bash
# Scanner environment and inputs were provisioned independently of HEAD.
set +e
/trusted/scanner/bin/hubgrard compare /snapshots/base /snapshots/head \
  --policy /trusted/policies/default.json \
  --ci --out /artifacts/unique-review-id
review_exit=$?
set -e
# The trusted CI artifact collector stores /artifacts/unique-review-id.
exit "$review_exit"
```

Use a new artifact directory per run; overwrite prevention is intentional. JSON
stdout is also supported with `--format json --ci`; progress never contaminates
it. `--out` emits text summary on stdout and writes all formats. No prompts,
terminal decoration, optional AI requests or model dependencies are involved.

Exit 0 means a complete PASS/PASS_WITH_WARNINGS or completed audit; exit 1 means
BLOCKED/REVIEW_REQUIRED; exit 2 means incomplete input/configuration or operational
failure. `--mode audit` retains findings but disables ordinary policy enforcement;
never interpret an incomplete audit as success. Empty snapshots remain explicit
with `source_status: no_workflows` and zero jobs. Enforce the presence of expected
workflows separately in trusted CI orchestration if required.

For context-bound approval enforcement, provide a separately controlled approval
store outside both snapshots, and add `--repo-id owner/repo --approvals
/trusted/approvals --policy approval`. Default comparison is read-only; do not
add `--record-observations` unless the trusted orchestration explicitly allows
journal writes. The local store must satisfy the same owner/mode/POSIX requirements
as a workstation store. Real CI deployment has not been verified here.

This process makes no claim of authenticated reviewer identity. Approval creation,
expiry, revocation and reapproval are local operations documented in
[approval-model.md](approval-model.md). Someone controlling the unsigned store or
reports can rewrite them. Policy and scanner provisioning remain independent of
HEAD; approval validity never overrides a mandatory blocking rule.
