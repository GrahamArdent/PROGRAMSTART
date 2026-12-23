# PROGRAMBUILD_FILE_INDEX.md

# Program Build File Index

This is the official index for critical Program Build files and key PROGRAMSTART methodology-support surfaces referenced by the orchestration protocol.
A PROGRAMBUILD critical control file missing from this index is not recognized. PROGRAMSTART support surfaces may be indexed for routing/discoverability without becoming PROGRAMBUILD control files.

---

## 1. Control Files

| File | Type | Status | Purpose | Canonical for |
|---|---|---|---|---|
| `PROGRAMBUILD_CANONICAL.md` | control | active | authority map, factual-versus-permission conflict boundary, bounded dependency-read scope and naming rules | document authority |
| `PROGRAMBUILD_FILE_INDEX.md` | control | active | inventory of critical files | file inventory |
| `PROGRAMBUILD_PLANNING_OPERATING_MODEL.md` | control | active | separates reusable methodology, project authority, non-authoritative idea preservation/promotion, active work, authority-derived objective terminal/discovery representation, JIT context, blocker scope/safe-lane reasoning, adaptive decision/evidence routing, accepted-recommendation resolution, convergence output/durable packet routing including reconstructable owner-native operationalization and `REFERENCE_PLAN` vs `ACTIVE_OPERATIONALIZATION`, checklist activation, external-resource evidence continuity, and evidence reuse | planning-to-execution operating model, receiving-seam and closure milestones, original-attempt recovery and owner gates, and [Mode C entry path](PROGRAMBUILD_PLANNING_OPERATING_MODEL.md#start-here-for-existing-work) |
| `PROGRAMBUILD_PORTFOLIO_CONTROL.md` | protocol | active | lightweight cross-project operator attention routing with external live-workspace boundary, bounded WIP, evidence freshness, and handoff back to project authority | reusable portfolio-attention semantics only — canonical for no project's state, scope, sequencing, or completion |
| `PROGRAMBUILD_WORK_PACKET.md` | template/protocol | active | compact logical work-packet semantics, conditional per-proposition test authority and bounded cross-system envelope, chat-detachment acceptance, recommendation accountability distinct from foreign completion, accepted-recommendation disposition/gate evidence, checklist completeness/closure, blocker/safe-lane fields, coordinated Mode-C lane selection with exclusive shared-mutation ownership when consequential resources overlap and positive execution-termination proof before release/transfer, task-scoped cross-repository dependency/authority evidence, operator/manual-gate handoff semantics including target/dependency-closure verification before exact human instructions, conditional Learning-Gate evaluation before close/handoff, plus optional persisted format | logical work-packet semantics |
| `PROGRAMBUILD_ADR_TEMPLATE.md` | template | active | MADR 4.0 format, status lifecycle, decision-log linkage, and supersession hygiene | ADR structure |
| `PROGRAMBUILD_CHANGELOG.md` | control | active | system-level change history | PROGRAMBUILD change history |
| `PROGRAMBUILD.md` | playbook | active | balanced default stage deliverables and operating practices | stage deliverables/base workflow |
| `PROGRAMBUILD_LITE.md` | variant | active | lean workflow | lite execution model |
| `PROGRAMBUILD_PRODUCT.md` | variant | active | standard production workflow with stage/risk-aware gates | product execution model |
| `PROGRAMBUILD_ENTERPRISE.md` | variant | active | high-consequence/audit-heavy workflow | enterprise execution model |
| `PROGRAMBUILD_KICKOFF_PACKET.md` | template | active | starter document pack and inputs | kickoff structure |
| `PROGRAMBUILD_SUBAGENTS.md` | catalog | active | optional specialist roles/prompts | subagent guidance |
| `PROGRAMBUILD_CHECKLIST.md` | checklist | active | reusable execution checklist plus derived checklist activation/source/status/closure discipline, including Effective Autonomy alternative-actuation checks before operator transport | execution tracking |
| `PROGRAMBUILD_IDEA_INTAKE.md` | protocol | active | 8-dimension idea/project-delta challenge; consumes captured/shelved idea evidence without treating capture as approval | idea intake |
| `PROGRAMBUILD_CHALLENGE_GATE.md` | protocol | active | Opening questions for risk-based review, A–H risk controls, cross-system ownership and useful-progress/recovery failure-domain lenses, plus variant/stage/risk-based gate-part selection and material-delta re-Challenge convergence, concrete changed-path walkthroughs and optional-cleanup boundaries and receiving-role walkthroughs, counterexamples and decision evidence at substantive-session closeout (§2.2), named cycle-challenge invocation, explicit legacy log dispositions and bounded authenticated merge-adapter limits | stage/convergence gates |
| `PROGRAMBUILD_GAMEPLAN.md` | playbook | active | canonical stage sequence and cross-stage validation without duplicating stage detail | execution sequencing |

---

## 2. Project Output Files

These are standard project artifacts. In PROGRAMSTART they remain reusable templates; filled content belongs in the real project repository.

| File | Type | Status | Purpose | Canonical for |
|---|---|---|---|---|
| `FEASIBILITY.md` | output | standard | go/no-go and kill criteria | project viability |
| `DECISION_LOG.md` | output | standard | material decisions, reversals, rationale | project decision history |
| `RESEARCH_SUMMARY.md` | output | standard | market/technical research evidence | research findings |
| `REQUIREMENTS.md` | output | standard | scope and requirements | product scope |
| `USER_FLOWS.md` | output | standard | primary workflows/state behavior where applicable | UX/flow behavior |
| `ARCHITECTURE.md` | output | standard | contracts, topology, data/trust model | technical architecture |
| `RISK_SPIKES.md` | output | standard | material unknowns and proofs | technical risk resolution |
| `TEST_STRATEGY.md` | output | standard | test model, traceability, evidence rules | quality model |
| `RELEASE_READINESS.md` | output | standard | launch convergence and operational readiness | release readiness |
| `AUDIT_REPORT.md` | output | standard | drift and risk findings | audit findings |
| `POST_LAUNCH_REVIEW.md` | output | standard | outcomes, lessons, follow-up | post-launch learning |

### Optional Persisted Preservation / Execution Aids

These artifacts are optional. Use an existing compatible project/workspace surface instead when one already exists.

| File | Type | Status | Purpose | Canonical for |
|---|---|---|---|---|
| `IDEA_LEDGER.md` | derived/reference output | optional | preserve worthwhile captured/candidate/investigating/shelved/accepted/rejected/superseded ideas without implying scope, priority, or execution | none — lifecycle semantics come from Planning Operating Model |
| `CURRENT_WORK_PACKET.md` | derived output | optional | replaceable persisted view of the current logical packet | none — must defer to source authority |

A portfolio-wide `IDEA_LEDGER.md` instance belongs in the operator's planning workspace or another dedicated portfolio system, not in PROGRAMSTART's reusable template repository.

---

## 3. Tooling, Enforcement, and PROGRAMSTART Support Files

| File | Type | Purpose |
|---|---|---|
| `.github/prompts/programstart-convergence-packet.prompt.md` | workflow guidance prompt | binds the program start cycle challenge phrase, reviews corrected plan/prompt pairs, runs bounded Challenge/re-Challenge convergence and renders concise operator output plus a derived Markdown Convergence Packet with owner-routed durability |
| `scripts/programstart_decision.py` | advisory tooling | routes a material decision to the minimum justified evidence/check/research depth; never a separate authority layer |
| `scripts/programstart_orchestrate.py` | advisory tooling | derives environment/mode/authority/blocker-aware execution contracts, including safe-lane, evidence-continuity, task-scoped cross-repository dependency/authority, and operator/manual-boundary guidance; free-form recommendation acceptance remains authority-derived in the agent protocol rather than brittle CLI keyword parsing |
| `docs/PROGRAMSTART_AUTHORITY_GAP_RECONCILIATION.md` | operational protocol | routes material derived findings that are absent from current owning authority through premise re-verification, real-owner selection, existing Mode-C authority reconciliation, return-to-origin behavior, and the existing Learning Gate; never an execution authority or new lifecycle |
| `docs/PROGRAMSTART_COST_GOVERNANCE.md` | protocol | owns the conditional decision-scoped Cost Envelope for paid/metered/quota-limited dependencies, cost-evidence freshness, cap/reuse/pay-when semantics, reasoning locality and the owner-required exact-work resource preflight, and the anti-registry guardrail; subordinate to project budget/architecture authority |
| `docs/PROGRAMSTART_EXTERNAL_CHANGE_MAINTENANCE.md` | operational protocol | classifies verified external ecosystem changes and routes them to no-op/evidence refresh/deterministic or bounded maintenance/material decision/failure behavior, including PR-vs-auto-merge gates and the optional Watchtower sensor/execution-plane boundary; subordinate to project authority and existing Cost/Challenge/Learning controls; external-change maintenance classification/event is derived operational evidence, not project authority, and never becomes architecture, budget, release, portfolio, or project authority by itself |
| `docs/PROGRAMSTART_LEARNING_LOOP.md` | protocol | owns owner-bound live proof durability and safe replay/postcondition interpretation, PROGRAMSTART acceptance-learning triggers, observation/rollup semantics, maturity rules, conditional persistence, and future-retest routing |
| `docs/PROGRAMSTART_LEARNING_ARCHITECTURE.md` | protocol | owns the conditional Learning Architecture Gate for learning-capable software, owner-routed operational learning, learning-data boundaries, evaluation/promotion/rollback discipline, and the prohibition on learned authority expansion |
| `docs/PROGRAMSTART_EFFECTIVE_AUTONOMY.md` | operational protocol | resolves effective autonomy as the intersection of project consequence authority, PROGRAMSTART governance, current Controller/Compute/worker/identity capability and evidence freshness; before an authorized mechanical consequence, resolves an accepted current canonical producer invocation from owner/path evidence; for credential/identity/trust/access gaps, recovers existing capability and applies the bounded human-enablement leverage test before expensive workaround engineering; otherwise requires proportional alternative-actuation search/composition before operator transport while preserving stronger gates | consequence-scoped autonomy and manual-boundary resolution |
| `docs/PROGRAMSTART_ACCEPTANCE_LEARNING_LEDGER.md` | derived rollup | concise lesson maturity/index view; not an activity log or project authority |
| `docs/PROGRAMSTART_REAL_WORLD_ACCEPTANCE_CHECKLIST.md` | checklist | real-project acceptance and Learning Gate closure checklist |
| `docs/acceptance/LEARNING_OBSERVATION_TEMPLATE.md` | evidence template | append-only meaningful PROGRAMSTART learning observation structure |
| `docs/acceptance/observations/*.md` | derived evidence | individual real-project/system observations used to mature or challenge lessons |
| `docs/acceptance/PROGRAMSTART_ACCEPTANCE_HISTORY_THROUGH_2026-08-27.md` | historical snapshot | byte-preserved detailed pre-learning-loop ledger history |
| `templates/portfolio/PROJECT_REGISTRY.yaml` | workspace template | reusable external live-registry schema; filled project state belongs outside PROGRAMSTART |
| `templates/portfolio/PORTFOLIO_STATUS.md` | workspace template | concise operator attention/status view with one primary build plus optional operator gate/fallback |
| `templates/portfolio/PORTFOLIO_HISTORY.md` | workspace template | meaningful attention transitions only; does not mirror repository history |
| `PROGRAMBUILD/OBJECTIVES.json` | project-owned enrollment record | accepted protected outcome and complete objective inventory; not a reusable Markdown output template |
| `PROGRAMBUILD/OUTCOME_PROOF.json` | derived project proof record | current source-bound requirements, implementation, composed scenario, environment and evidence for every objective |
| `PROGRAMBUILD/RESEARCH_EVIDENCE.json` | project-owned enrollment record | material prerequisite evidence, current entry bindings and native accepted work scope |
| `scripts/programstart_research_admission.py` | enforcement | shared evidence integrity, currentness, scope and dependent phase admission |
| `schemas/research-evidence.schema.json` | schema | companion record shape; runtime additionally checks native acceptance and bytes |
| `docs/RESEARCH_ADMISSION_ENFORCEMENT.md` | enforcement contract | research admission, semantic review and installed coverage limits |
| `scripts/programstart_objective_proof.py` | enforcement | fail-closed objective preservation and proof admission shared by workflow, validation, closure and merge consumers |
| `docs/OBJECTIVE_PROOF_ENFORCEMENT.md` | enforcement contract | objective record schema, owner acceptance, source/run bindings, trust boundaries and migration limits |
| `scripts/programstart_required_context.py` | enforcement | bounded exact required-document evidence for the existing semantic input; no fetch or authority grant |
| `scripts/check_commit_msg.py` | enforcement | validates Conventional Commits |
| `.github/instructions/conventional-commits.instructions.md` | instruction | commit message rules |
| `.gitlint` | spec-reference | commit-message enforcement spec |
| `docs/decisions/README.md` | index | MADR decision-record index |
| `docs/decisions/NNNN-*.md` | decision record | durable MADR records |
| `noxfile.py` | automation | nox session definitions and local/full convergence composition |
| `.vscode/tasks.json` | tooling | editor workflow shortcuts |
| `.github/workflows/manual-convergence.yml` | repo-specific automation | PROGRAMSTART full repository gate, manual `workflow_dispatch` only; not a generated-project bootstrap asset |
| `templates/github-workflows/full-ci-gate.yml` | generated-project template | manual-only full gate materialized into generated repos; projects may add automatic triggers when justified |

---

## 4. Shaping Prompts

Prompts live in `.github/prompts/`, are registered in the process registry, and must follow `PROMPT_STANDARD.md` where applicable.

| File | Stage | Purpose |
|---|---|---|
| `shape-idea.prompt.md` | 0 | idea/delta decomposition plus conditional adaptive evidence routing |
| `shape-feasibility.prompt.md` | 1 | kill criteria and viability |
| `shape-research.prompt.md` | 2 | evidence gathering |
| `shape-requirements.prompt.md` | 3 | requirements/flows |
| `shape-architecture.prompt.md` | 4 | topology/contracts/technology |
| `shape-scaffold.prompt.md` | 5 | skeleton and structural guardrails |
| `shape-test-strategy.prompt.md` | 6 | test/evidence strategy |
| `shape-release-readiness.prompt.md` | 8 | release convergence |
| `shape-post-launch-review.prompt.md` | 10 | outcome/learning review |

---

## 5. Index Rules

- Add new **critical PROGRAMBUILD control files** here when created.
- Index PROGRAMSTART support protocols/artifacts here when the orchestration system depends on them for discoverability/authority routing.
- Mark files as active/deprecated/replaced/derived as applicable.
- Do not create synonyms for the same purpose.


### Foundation integration locations

The existing `PROGRAMBUILD_IDEA_INTAKE.md` control contains "Outcome and information
foundation"; project objective enrollment now adds `OBJECTIVES.json` and `OUTCOME_PROOF.json`
as specified in `docs/OBJECTIVE_PROOF_ENFORCEMENT.md`. Greenfield AGENTS.md is a
project-owned, generated navigation file, not canonical concern authority. The existing
bootstrap implementations generate it and preserve local edits; managed sync excludes it.

### Operation receipt enforcement
The canonical durable-operation rule is implemented by scripts/programstart_operation_receipts.py and the existing factory/validation/bootstrap entry points. config/operation-receipts.json inventories declared adapters and failure/recovery proof; generated projects receive a required empty inventory and must complete it before the scaffold/implementation/release gates. Structural references alone never establish behavioral or installed coverage.
