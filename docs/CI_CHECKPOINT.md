# Local batch checkpoint — held hosted rollout

The reusable implementation extends the grouped checkpoint in
GrahamArdent/resume-creator-v6 at script blob
`fd6646448336448ae5387e1015ba215ac0b7ad45`. It does not replace that
project's working hosted dispatcher. PROGRAMSTART supplies the common local
implementation and a deliberately unconfigured profile template; each project
owns its commands, full publication recipe and acceptance criteria.

Finish a coherent batch locally, commit it on an isolated branch, then run:

```sh
python3 scripts/programstart_ci_checkpoint.py plan --base FULL_ACCEPTED_BASE_SHA
python3 scripts/programstart_ci_checkpoint.py qualify --base FULL_ACCEPTED_BASE_SHA --batch BATCH_ID --scope 'Bounded source change'
python3 scripts/programstart_ci_checkpoint.py status --base FULL_ACCEPTED_BASE_SHA
```

Audio keeps the same implementation under `tools/`; use that path and
the adjacent `tools/ci-checkpoint.json` profile automatically. GCRM and PROGRAMSTART use `scripts/`
and `scripts/ci-checkpoint.json`. These commands do not fetch or write GitHub.
The operator must first reconcile the exact base with the current owner through
an admitted read route; a locally present ancestor is not proof that it remains
the current release base. Do not use another chat's live working tree.

The default `checkpoint-source` profile proves this checkpoint/held-workflow
change only. Its explicit changed-path allowlist refuses unknown or mixed
application impact. It is not an optimization that drops application tests from
a release. `--profile publication` invokes the repository's broader existing
publication recipe; all listed gates are required. Missing tools, unavailable
fixtures, nonzero exits, timeouts and dirty source fail qualification. No
advisory conversion or test suppression is introduced. Original test steps,
matrix members, permissions, versions and security checks are retained in the
held workflows. Cross-platform/browser/provider/product acceptance remains
distinct from a Linux local source result.

Receipts and hashed logs live under `.git/ci-checkpoints`, following the existing
checkpoint convention. They bind repository, exact head/base, profile, changed
paths, policy/workflow hashes, environment and command selection. They are never
committed into the source they identify. A clean candidate is checked before
and after execution. Success can be reused for 24 hours only with identical
bindings and intact logs. Repeating qualification reuses the original batch
instead of running it again. A changed source/base/policy/environment needs a
new qualification. Unknown, interrupted or failed originals are retained and
hold retries; inspect the original claim, PID, receipt and logs before a
reviewed repair. A leftover claim is not automatically expired or deleted.
This local claim is not a cross-host dispatch lock.

All supplied workflows are manual-only and every job has a literal false hold.
No setting or command in this rollout enables hosted execution. `dispatch`
returns `HOSTED_ACTIONS_BLOCKED` without calling a provider. The account spending
block is also retained. No PR is opened, workflow dispatched, rerun requested,
installation performed or Controller work enrolled by this tool. A skipped held
workflow is not gate success. Do not manufacture an empty commit to obtain a new
attempt, relabel an old run, or reinterpret missing hosted checks as acceptance.

### Necessity is derived from existing rules and evidence

`assess` is a read-only eligibility decision; `dispatch` retains the rollout
hold. Both report `dispatch_performed=false` and `execution_permitted=false`.
Caller justification, account headroom and owner projection booleans cannot
establish necessity. Routine checks remain local; a supported native Actions
requirement can be eligible when all evidence and separate budget admission pass.

`--task-context` and `--action-request` retain exact task/objective/repository/
target/candidate/effect (`ci-check`) binding. The task must be ACTIVE, have no
explicit no-paid stop and have a positive task allowance (missing defaults $0).
The request supplies known integer-cent estimate/hard maximum, native-only
necessity, workflow filename/content digest, sorted unique job names, local
receipt digest and original operation ID. Unknown/extra/duplicate/malformed input
holds. Supply `--root`, `--config`, `--profile` and exact `--base` for the actual
local qualification (the usual adjacent config is the default).

`verify_hosted_necessity` is now called directly by the guard. It uses these
existing sources, not a new necessity registry or narrative approval file:

1. Existing local profile and checkpoint receipt: the profile bytes must match
   the accepted base before any environment-observation command runs. Existing
   binding/verify_receipt validate exact repository, candidate, base, profile,
   paths, policy/environment/command selection, successful outcome, age and
   actual hashed gate logs. The requested digest must name that real receipt.
2. GitHub's current default branch and repository identity, legacy required
   status checks and effective branch rulesets, through the existing native GET
   adapter. A required context must be explicitly bound to the independently
   observed GitHub Actions app. An EN Local Acceptance app requirement is not a
   hosted requirement; an unbound producer does not establish a need for Actions.
3. Actual workflow bytes at that accepted branch SHA, compared with the candidate
   Git blob and requested workflow digest. The existing safe YAML loader derives
   static job names, held/active state and required dependency closure. The exact
   jobs that would run must equal that minimum closure and use supported literal
   GitHub-hosted runner labels. Self-hosted/custom runners do not establish a paid
   hosted requirement. Broader workflows hold.
4. Native workflow run history, across operation IDs and with bounded pagination.
   A usable successful result on this exact candidate is reused; incomplete,
   pending, failed or otherwise existing originals hold for recovery, not a new
   dispatch. Successful run conclusions alone are insufficient: actual required
   job conclusions are checked. Incomplete history is unknown, never permission.
5. A second read of accepted branch/rules/repository identity and local binding
   detects changes during observation. The returned evidence names the accepted
   owner SHA, actual rules digest, required jobs and local receipt digest.

The first supported necessity rule is deliberately concrete: a static manual
workflow containing checks required from the GitHub Actions app. Literal held
jobs, matrices, dynamic job conditions/names/runners, reusable jobs, workflow-only
rules and unsupported schemas hold for owner reconciliation. It does not infer
new requirements from changed filenames or free text, waive a required check,
change branch rules, or claim a complete GitHub expression/rules engine. Both
legacy and ruleset-required checks are supported. Future policy forms need their
own verified existing owner binding; unsupported is not unnecessary or waived.

Separate `admission_reader` supplies existing authenticated task/spending/claim
admission. No CLI approval JSON, arbitrary module/executable or credential is
accepted as an authorization source. Required projection fields remain status,
owner_ref, admission_id, task_sha256, request_sha256, operation_id, observed_at,
expires_at, original_state, existing_evidence_sufficient, task_allowance_cents,
budget_available_cents, reservation_cents, budget_current,
budget_includes_outstanding and claim_state. Native vetoes remain controlling.
The former requirement_ref/why_en_insufficient/required_jobs/
local_receipt_current/workflow_selection_verified fields do not establish proof;
the guard derives necessity and local/workflow validity from actual sources.
Budget must be current, include other outstanding work and an exact existing
RESERVED claim for the hard maximum. Available funds include this original's own
reserved allocation, so exact-budget work is not rejected by double subtraction.
No reservation or authority is created here. No live admission reader is
installed by this source change; tests use explicit doubles for admission/API
transport but real Git fixtures, workflow parsing, qualification and log checks.

The production necessity GET function reuses programstart_actions_policy's
existing github_api adapter. It has no mutation, dispatch, credential setup,
service, queue, scheduler or new infrastructure. The accepted live route still
owns authenticated admission, atomic claim consumption, durable operation
receipts, last-moment revalidation and provider result recovery. Adoption and installation follow the existing DEC-027
application-owned release route. Retain the accepted commit, installed module
path/byte readback and offline behavior in the native owner release evidence; a
source merge alone is not installation proof. Direct gh/connected tools and old copies are
not intercepted. Local plan/qualify/status and original receipt reuse are intact.

Before any future hosted activation, the existing responsible owner must adopt
the actual source and integrate the existing Controller/Compute admission,
budget and original-operation receipts. Require exact current head/base/policy
and local receipt, a fresh explicit normal-cost estimate and hard maximum,
available cumulative budget reconciled with outstanding work, an owner-native
atomic shared claim, and original-run lookup/recovery before a single dispatch.
Unknown budget/provider state holds. Recovery of an existing useful run precedes
new spend. Required final hosted jobs must actually succeed, not be missing,
skipped, cancelled or failed. Event-specific PR/base inputs in the retained job
bodies must be adapted and tested before removing a hold: manual-only triggers
do not manufacture pull-request event fields. Restoring the old automatic
triggers is not activation. This phase intentionally has no replacement
dispatcher, scheduler, service, global ledger or runner fleet.

Local attestations are unsigned and forgeable by an administrator. Hashes detect
ordinary mismatches, not trusted execution or owner acceptance. This instruction
does not intercept direct GitHub APIs, other branches/defaults, repository
settings, billing, other projects or existing installed consumers. Source-only
adapters do not activate themselves. Preserve Controller #648, its originals,
ae54 and the held pair, and preserve GCRM's useful original run 52187674136.

## Future-project scrutiny — owner decision December 28, 2026

Use one common checkpoint/Actions policy and each project's own local recipes.
Prefer the existing methodology-only bootstrap for leaf apps that do not need
factory development tooling. No Actions workflow is also a valid zero-spend
starting state. Full bootstrap remains available when its tooling is actually
needed; it never grants automatic matrix execution.

The same workflow checker now runs at full and lean bootstrap completion,
PROGRAMBUILD attachment, post-scaffold factory creation, the native local
GitHub creation helper, ordinary rule/all validation and the existing read-only
publication gate. It permits zero workflow files and rejects any automatic
trigger, unheld job, invalid YAML or bypass workflow. This does not add another
queue, scheduler, registry, receipt ledger or spending authority.

Before future hosted use, existing project owners must record why local proof is
insufficient, exact candidate/receipt, selected required jobs and platforms,
expected normal cost and hard maximum, fresh cumulative budget including
outstanding work, the existing owner-native shared claim, and original-run
reuse/recovery. Missing or unknown admission means hold. Account spending blocks
remain absolute. An unsigned local file is not owner-native budget proof.

These source changes must be adopted into the actual generator/runtime before
new projects inherit them. Direct GitHub/API writes, old installed pins, native
mailbox content publishers and third-party integrations are not mechanically
intercepted by the local guard. Their existing owner must qualify the same
pre-publication boundary before they can claim this coverage. Keep Actions held
on those routes until that is demonstrated. Do not claim account-wide enforcement
or alter account/repository permissions as part of this source-only change.

The target-local check is `programstart target --repo PROJECT validate --check
ci-actions` from the accepted runtime. Full projects can run `programstart validate
--check ci-actions`. This checks the selected project, including newly added
workflows, without pulling factory suites into a lean application. Status/read-only
inspection remains available while publication is held.

For a provider-enforced backstop, the existing creation/publication owner must
disable repository Actions and independently verify that state before a new
project's first workflow publication. GitHub exposes that native setting and
its permissions API; no new service is needed. The local checker does not perform
or prove this administration effect. Keep new-project Actions eligibility held
until the actual owner route qualifies it, including unknown-result recovery.
Primary source: https://docs.github.com/en/rest/actions/permissions

## Native policy adapter and publisher adoption

The local creator now disables Actions through the existing per-operation Receipt
before returning after creation, then independently checks the immutable repository
identity and native disabled state. Already-disabled and uncertain originals use
readback, never a replacement PUT. The actual pre-push hook verifies the destination
URL's native Actions-disabled state before its local confidence gate. These are
implemented consumer checks; protected/native mailbox pins still require their own
release admission, and PROGRAMSTART main still requires its native Required PR Gate.
No alternate status, rules change or admin bypass is supplied by this adapter.
