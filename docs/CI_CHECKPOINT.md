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
