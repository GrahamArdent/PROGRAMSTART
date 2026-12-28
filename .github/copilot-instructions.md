# PROGRAMSTART Repository Instructions

## Repository Role

PROGRAMSTART is a reusable planning/delivery system. `PROGRAMBUILD/` owns reusable project methodology; `USERJOURNEY/` is optional journey-planning. Machine-readable workflow rules live in `config/process-registry.json` and are preferred over conversational memory.

The key words MUST, MUST NOT, SHOULD, SHOULD NOT, and MAY in authority docs follow RFC 2119.

## Startup / JIT

Do not read the documentation tree up front.

1. inspect current repository/PR state;
2. use `scripts/programstart_status.py` / `programstart status` and `programstart guide --system <system>` to orient;
3. identify the current strategic execution spine/stage;
4. load only the exact authority sections/evidence needed for the current task;
5. use `.github/instructions/source-of-truth.instructions.md` for detailed JIT behavior.

## Portfolio Attention Checkpoints

`PROGRAMBUILD/PROGRAMBUILD_PORTFOLIO_CONTROL.md` defines optional cross-project attention routing. Portfolio attention is derived operator context, never project execution authority.

- Do **not** read, rebuild, or refresh a live portfolio workspace on every project turn.
- At startup inside a specific project, project authority remains primary. Portfolio state is relevant only when the operator asks a portfolio-level question or when a meaningful project checkpoint can invalidate the current portfolio row.
- A meaningful portfolio checkpoint includes a milestone/packet merge or closure, blocker/operator-gate change, dependency change, explicit pause/resume, or provider/runtime evidence that materially changes the project's next executable action or attention class.
- At such a checkpoint, if an already-authorized live external portfolio workspace is available and writable, reconcile only the current project's row and meaningful attention history after project truth has been reconciled in its owning repository.
- If the external workspace is unavailable, unwritable, or would require crossing an unapproved repository boundary, do not block truthful project closure. Report portfolio reconciliation as pending rather than inventing or silently persisting state elsewhere.
- When the operator asks "what should we work on?", "where should my attention go?", or equivalent across projects, use the live portfolio workspace first when available, refresh only evidence that could change the decision, and apply the bounded `OPERATOR_GATE` + `PRIMARY_BUILD` + `SECONDARY_READY` model from Portfolio Attention Control.
- Staleness is never urgency. Paused/parked work must not rise in priority merely because time passed.
- Portfolio state can never close a project milestone, approve a release, change project scope, or override newer repository/runtime/provider truth.

## External Change Maintenance

`docs/PROGRAMSTART_EXTERNAL_CHANGE_MAINTENANCE.md` defines the bounded maintenance response when a verified provider/tool/platform/model/API/runtime/plan change may invalidate PROGRAMSTART or a managed project's current assumptions.

- Do not terminate at notification when the correct response is safely deterministic. Classify the verified change as `no_effect`, `evidence_refresh`, `deterministic_maintenance`, `bounded_behavioral_maintenance`, `material_decision`, or `automation_failed`.
- Use official/current evidence plus live repository/project authority before claiming impact. External news is evidence, not architecture or project authority.
- For authorized `deterministic_maintenance`, prepare the smallest focused branch/PR and run the smallest sufficient truthful validation without asking the operator to relay routine maintenance steps.
- Auto-merge is a stronger trust level than automatic PR creation. It is allowed only when target-repository policy explicitly permits the playbook and required enforced validation is actually green; otherwise remain PR-only.
- Architecture, security/privacy/legal, billing/spending, migrations/data, destructive actions, release authority, project scope/sequencing, secrets, and other hard-to-reverse decisions retain their stronger project/operator gates.
- If multiple projects are affected, route each through its own current authority/Mode-C delta and repository PR boundary. Never turn one provider change into an implicit portfolio-wide mutation transaction.
- Watchtower may supply authenticated/deduplicated incident evidence and may later execute policy-scoped maintenance when Watchtower's own authority permits it; observe-only Watchtower deployments remain sensor/evidence sources only.
- Successful routine maintenance should be quiet or digestible. Notify the operator when a decision/action is required, evidence is ambiguous, cost/security exposure changes, validation fails, or automation cannot safely continue.

## Authority Rules

- Preserve one strategic execution spine per real project.
- Research, audits, readiness reviews, checklists, and work packets are evidence/derived aids unless canonical authority adopts them.
- Existing/in-flight projects keep their current roadmap/game plan unless replacement is explicitly approved.
- Update a concern's canonical owner before dependent representations.
- If implementation would prospectively contradict `ARCHITECTURE.md`, update architecture/decision authority in the same coherent change first.
- If validated behavior reveals stale descriptive documentation, reconcile it before further dependent work under `PROGRAMBUILD_CANONICAL.md` rule 1. Working code or passing tests cannot authorize a consequence; unauthorized behavior remains a defect, not a permission change.

## Work Packets

A direct request to run a **program start cycle challenge** invokes the existing
`.github/prompts/programstart-convergence-packet.prompt.md` and canonical
Challenge Gate §§2.2–2.3. Explain questions about the phrase without dispatching
work; the phrase does not grant new execution or release authority.

`PROGRAMBUILD/PROGRAMBUILD_WORK_PACKET.md` defines packet semantics.

Use the compact logical packet by default. Persist `CURRENT_WORK_PACKET.md` only when multi-session/multi-agent coordination, risk, dependencies/blockers, or resumability makes persistence useful. A packet never becomes strategic authority.

## Verification Economy

- Reuse trustworthy verification until a relevant invalidation trigger occurs.
- During a slice, run the smallest sufficient verification for the changed/at-risk surface.
- Widen at meaningful convergence boundaries, not from an arbitrary feature/time counter.
- Do not rerun broad checks merely because a session changed.
- Use the manual convergence workflow only when a full-repository gate is actually warranted.

## Publication / Quality Gate

KB track freshness is checked separately with `programstart validate --check kb-freshness`. Aggregate publication validation does not require the ten-track research refresh.

Before publishing a commit, push, PR update, or equivalent remote mutation, follow the clean-candidate contract in `.github/instructions/source-of-truth.instructions.md`.

- Use the owning repository's existing formatter/fixer/lint/type/test/build/guard commands; do not impose a universal toolchain.
- Run deterministic preparation before publication. If a deterministic tool modifies files, inspect and incorporate the appropriate changes, then rerun the affected gate. Autonomous auto-fix is bounded to two mutation passes before diagnosis.
- Run the repository-defined pre-push/publication confidence gate when an executable candidate workspace is available.
- Git CLI hooks are enforcement only for Git paths that actually invoke them. API/connector publication paths bypass Git hooks and MUST run equivalent candidate validation explicitly when an executable candidate surface exists.
- If an API/connector path cannot execute the repository contract, record that limitation and do not claim local/pre-push validation. The owning remote verifier supplies authoritative source acceptance. Under DEC-027,\n  PROGRAMSTART uses the admitted EN Local Acceptance check from App6436167 while\n  Actions remains disabled. Browser/product/release proof remains separately required.
- Never suppress, waive, relabel, or auto-commit around a genuine semantic, test, schema, security, dependency, build, or runtime failure merely to obtain green CI.

## Preferred Commands / Enforcement

- `scripts/programstart_status.py` / `programstart status` — current strategic orientation
- `scripts/programstart_step_guide.py` / `programstart guide --system <system>` — JIT baseline
- `scripts/programstart_drift_check.py` / `programstart drift` — authority/registry drift when relevant
- `scripts/programstart_validate.py` / `programstart validate ...` — required validation/convergence checks
- `scripts/programstart_workflow_state.py` / `programstart advance ...` — workflow transitions

Prefer registry-backed commands over freehand reconstruction of execution order.

## Editing / Governance

- Keep changes bounded and coherent.
- Do not create documentation diaries for micro-steps.
- Record evidence once and reference it elsewhere.
- Use `PROGRAMBUILD/DECISION_LOG.md` for ordinary material choices; record durable architecture/policy decisions in `docs/decisions/` when the current ADR policy warrants it.
- All `.github/prompts/*.prompt.md` files must follow `.github/prompts/PROMPT_STANDARD.md`; internal build prompts are exempt where the standard says so.
- Commit messages must use Conventional Commits.

Repository boundary is explicit: distinguish necessary reads from mutations. Within an authorized cross-owner objective, bounded task-relevant dependency contract and evidence reads MAY proceed through an admitted read route. Record the owning repository and exact source binding. Shared ownership or history alone does not establish a dependency; unrelated exploration and secret access remain outside this exception.

Foreign repository mutations require current authorization for the exact repository, effect and target, plus applicable native admission. A dependency read or repository relationship MUST NOT grant mutation permission. A blocked mutation MUST NOT stop independent authorized work. Editing, staging, committing, pushing, merging and deploying are mutations. If the precise required authority is missing, stop that consequence and request the missing decision; reuse approval already granted rather than asking for generic confirmation again.

## Success Test

An agent should quickly answer: what is authoritative, what is happening now, what context is needed, what evidence remains valid, what changed enough to verify, and what proves this slice is done.

If answering those requires reading the whole repo or interpreting competing plans, simplify before adding more process.

## Mandatory durable operation receipts

Apply PROGRAMBUILD_CANONICAL.md's durable-operation rule and ADR-0029 for every new program, irrespective of variant or creation transport. Reuse the responsible owner's native receipt system. Before a consequential dispatch, require a durable original operation/input binding; logging failure blocks that guarded effect. Preserve pre-execution rejection separately from UNKNOWN and recover the original before retry. Do not classify RETURNED as verified business acceptance.

Bootstrap supplies config/operation-receipts.json; complete the actual adapter and failure/recovery test inventory before scaffold completion, implementation entry or release. The existing stage validator enforces these declarations; actual dispatchers and behavioral tests enforce runtime behavior. Direct tools, third-party approval internals and legacy installed pins remain uncovered unless explicitly instrumented. Do not claim a Markdown rule changes their behavior or that a source merge deploys them.

### Local publication gate scope
Install and verify the actual effective hook with
uv run python scripts/install_hooks.py and its --check option.
The hook requires clean pushed HEAD before and after validation. The local
gate_safe session uses one locked environment, pinned hygiene checks without
source mutation, complete source tests with explicit helper import paths,
metadata validation, committed changed-surface checks against the fetched
publication base, and strict docs build. Browser outcome proof remains in the
independent full CI/smoke workflows on supported runners; local success does not
certify browser, release or product acceptance. API/connector writes still bypass
Git hooks and require explicit candidate validation under the existing contract.

## Hosted Actions scrutiny for future projects

Before initial workflow publication, run the shared target-local `validate --check
ci-actions` and the project's own publication recipe. Full/all validation and the
existing read-only publication gate use that same checker. Generated workflows stay
manual-only and held; methodology-only projects can begin with no workflows. Never
copy factory test matrices into a leaf project merely to look standardized.

Before later hosted use, retain the actual purpose, exact local receipt/candidate,
required job set, expected cost and hard maximum, fresh cumulative budget including
outstanding work, original-run reuse/recovery and existing owner-native shared
admission claim. Unknown or missing evidence holds. Reuse existing receipts and
Controller/Compute admission; no new queue, scheduler or spending authority.

Use GitHub's native repository Actions-disabled control as the provider backstop
for new projects before their first workflow content publication, through the
existing creation/publication owner's admitted administration route. Creation alone
is not Actions eligibility. Retain independent disabled-state readback; uncertain
settings effects recover their original operation instead of being replayed. That
provider integration is not implemented or activated by the local source checker.
Old installed pins and direct/API publishers must qualify this boundary before
claiming coverage. No source rule or manual trigger supplies spending permission.
See docs/CI_CHECKPOINT.md for the current local implementation and proof limits.

The native policy adapter is scripts/programstart_actions_policy.py. The local
creator calls its receipted disable/readback after repository creation; the
pre-push hook verifies the actual destination URL before the confidence gate.
No adapter enables Actions or bypasses a required hosted check. A blocked native
merge remains blocked even when local source validation succeeds.
