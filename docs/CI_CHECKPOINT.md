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

### Selective hosted CI assessment and $0 default

The existing command provides read-only `assess` as well as local `plan`,
`qualify`, `status` and held `dispatch`. Necessary, authorized hosted checks can
now receive `ELIGIBLE` (exit 0). Other requests receive `HOLD` (exit 2). An
eligibility decision never launches CI: both outcomes explicitly report
`dispatch_performed=false` and `execution_permitted=false`. `dispatch` retains
the existing source-rollout hold even for an eligible assessment.

This corrects the previous refusal-only guard. The target policy is routine
checks on EN, with the smallest owner-required hosted job set when EN cannot
satisfy that requirement. Account headroom and extra confidence are not reasons
to run CI. Missing task spending allowance still defaults to $0; a positive
caller-declared allowance alone never supplies authority.

`--task-context` and `--action-request` take bounded JSON objects. Both require
identical `task_id`, `objective`, `repository`, `target`, `candidate_sha` and
`effect` (`ci-check` only). The task requires `state=ACTIVE`, boolean
`no_paid_checks=false` and an explicit positive `paid_allowance_cents` for hosted
eligibility. The request requires integer `estimated_cost_cents` and
`hard_max_cents`, `necessity=native-only`, exact `workflow` filename,
`workflow_sha256`, sorted unique `jobs`, `local_receipt_sha256` and stable
`operation_id`. Booleans, strings, negative, fractional, nonfinite or unknown
costs, duplicate/extra fields and malformed identities hold. Legacy requests
without hosted proof fields remain refusal-compatible; they cannot be eligible.

A positive result additionally requires `main(..., admission_reader=...)` or
`assess_hosted(..., admission_reader=...)` to receive an accepted host-owned
reader of the existing native owner admission. No CLI flag selects a reader,
approval JSON, executable or alternate credentials. The default is no reader
and therefore HOLD. A test double is not native admission; no live reader is
installed or authenticated by this source change.

The reader accepts only task/request SHA-256 bindings and returns its trusted
projection of existing authenticated owner records. It must be read-only and
must NOT create claims, reserve money, dispatch, retry or reinterpret an unsigned
file as approval. The projection is this consumer's integration contract, not
a new ledger, registry, authority source or generic provider adapter:

- APPROVED status, exact task/request digests and original operation ID;
- nonempty owner/admission IDs, requirement reference and why EN is insufficient;
- exact required jobs, a current local receipt, and verification that the pinned
  workflow actually selects only that required job set, including unavoidable
  admission/final jobs; listing a small set while running a broad matrix fails;
- observation no more than 60 seconds old, with expiry within 300 seconds of
  observation, and no expired or future-dated snapshot;
- original operation NOT_SUBMITTED and explicit insufficient existing evidence
  for this exact candidate/requirement (look up useful runs across operation IDs);
- current task allowance and available budget including outstanding work,
  with the existing owner-native RESERVED claim for exactly the hard maximum.

Required keys are `status`, `owner_ref`, `admission_id`, `task_sha256`,
`request_sha256`, `operation_id`, `required_jobs`, `requirement_ref`,
`why_en_insufficient`, `local_receipt_current`, `workflow_selection_verified`,
`observed_at`, `expires_at`, `original_state`, `existing_evidence_sufficient`,
`task_allowance_cents`, `budget_available_cents`, `reservation_cents`,
`budget_current`, `budget_includes_outstanding`, and `claim_state`.
All proof/currentness flags require actual booleans. The hard maximum must fit
both the task declaration and native task/remaining/reserved budgets. Missing,
denied, stale, mismatched or unknown evidence holds. Existing/unknown originals
must be reused or recovered, not retried through a fresh operation ID. An explicit
no-paid stop or closed task holds before the reader is called. PR72 release or
product-acceptance effects remain outside this CI-only route.

`budget_available_cents` means the amount available to this original operation
after other outstanding work is accounted for, including this operation's own
reserved allocation. Do not subtract its reservation twice. An exact-budget
authorized check can be eligible; the guard does not insist on spare headroom.

The accepted native route still owns authentication, atomic single-use claim
consumption, durable operation receipts, revalidation at the effect boundary,
actual workflow/job selection and provider result recovery. This assessment
neither implements those facilities nor replaces them; no new infrastructure is
introduced. A later live integration must qualify that existing boundary before
executing. Direct `gh`, connected GitHub tools and old installed copies remain
outside this consumer. Local qualification/status and receipt reuse are unchanged.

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
