# Durable operation receipt enforcement — 2026-12-22

Scope: PROGRAMSTART factory/bootstrap/stage gates and the existing Audio Isolater download gateway. Owner authorization: Graham explicitly requested implementation, Program Start Challenge, failure/recovery testing, durable results and inheritance for newly created programs. This report is derived evidence, not a new strategic plan. No Controller648 change, paid run, HTTPS-approval replay or migration of unrelated programs is selected.

## Authority and candidate
Current Paths entry blob942ed4befc9686a66f571054e31b70d88766d019; PROGRAMSTART Challenge Gate88497b053dae8548d2474a245eed98d54488a820; current AGENTS/canonical repository publication contract consumed. Policy decision DEC-027 / ADR-0029 adopts the mandatory rule; candidate source is this coherent change. Root methodology source will become default only after repository acceptance/merge. Existing projects require their own qualified adapter adoption. Current source exception evidence records error type/classifier; detailed redacted provider bodies remain owner-adapter evidence and are not universally captured by the generic guard.

## Opening questions
False success: a file saying logged while the effect occurred first; UNKNOWN silently reset and replayed; a matching receipt treated as business acceptance; a server log used to infer a host approval result; file-path coverage treated as runtime instrumentation. Reusable proof: Audio backend unchanged at runtime_digest f261ed45ece8b960e6c4ced36c26cdba4007c5931041bcf097ad5bcf25fa3756, original review call f7cff2e8-79d6-4ebd-b026-bd9e32a2bd6c, existing receipt/recovery rules. Affected consumers: factory, bootstrap/init/create, stage validators, existing log CLI, generated repositories and the audio download gateway.

## Implemented path
The receipt adapter reuses owner requests/ORIGINAL_ID storage with operation-receipt.json, original input digest, ordered events and cooperating-writer lock. Atomic replacement, file fsync and POSIX directory fsync precede effects. Only PREPARED dispatches; DISPATCHED/UNKNOWN/RETURNED/REJECTED/VERIFIED cannot replay. Later native observations retain original identity and append evidence without resetting state. The existing programstart log command can recover a bound receipt without dispatch; wrong digest refuses.

Factory GitHub creation and service provisioning are guarded at the existing CLI dispatch boundary. The provisioning group is held as one original if a later provider stage fails. Each actual provider call additionally has its own bound receipt and persists allowlisted non-secret native project identifiers before the next provider starts. Neither the group nor a child is automatically retried. Native business acceptance remains the provider/owner's responsibility. No raw args, tokens, audio, provider bodies or credential URLs are written to generic receipts; sanitized evidence refs and input hashes are retained. Direct low-level helper calls outside the guarded factory entry remain outside runtime interception.

New bootstrap emits required config/operation-receipts.json with empty routes, including no-starter creation. Scaffold/implementation/release checks reject missing/disabled policy, undeclared routes and unavailable or foreign adapter/test paths. Force bootstrap preserves existing route inventories. These checks enforce structural declaration and test references; ordinary CI executes tests. They cannot prove complete instrumentation of arbitrary future code or control third-party approval internals. No blanket existing-project or universal interception claim.

Audio gateway installed the same adapter as an explicitly bound local source copy, retains header/path-free journal fallback and returns X-Operation-ID. If receipt admission fails it returns503 before upstream contact. Denial/status/interruption facts are retained under the existing owner's deployment receipt directory. Exact later-arriving native approval response is preserved with the original call ID, classifier APPROVAL_EXPIRED_OR_INVALID, provider-reported NOT_STARTED and immutable evidence hash. This is late observation, not invented historical pre-dispatch proof.

## Material Challenge cycle and corrections
Same-assistant review, parts A/B/C/D/E/F/G/H relevant to persistence/trust/creation:
- Rejected instructions-only enforcement and a universal collector; reuse actual adapters and existing owner receipts.
- Found dot/dot-dot operation IDs could escape a folder; reject them and test.
- Found changing input options could mint a new ID for the same factory target; stabilize logical target ID and reject a changed original digest.
- Added directory-entry fsync, not only file flush, before dispatch.
- Found observe(PREPARED) could reset UNKNOWN; forbid it and test no effect replay.
- Allow late terminal evidence without reopening the outcome, while rejecting conflicting duplicate events.
- Preserve inventory across force bootstrap; do not replace an owner declaration with template defaults.
- Found a grouped provisioning guard could lose the first provider's identifiers after a later failure; added child receipts and allowlisted native IDs, with a partial-failure/no-replay/secret-exclusion regression.
- Restrict coverage proof paths to the actual owner tree, including symlink escape.
- First live permission-failure fixture chmodded the parent above an already writable requests directory. Corrected it to the actual write directory; no implementation waiver.
- Broad test collection required the existing tests directory on its import path; documented local conftest compatibility fix.
- Changed methodology content invalidated the existing parity source fingerprint; refreshed the affected planning and JIT source bindings, preserving prior obligations and honest partial runtime states. The fingerprint is formatted in the existing8-hex-chunk representation for non-secret hashes; no secret exemption added.

Fresh opposition review of the corrected guard: disk full before admission -> zero effect; process death after durable dispatch -> original held; lost terminal write -> no second dispatch; late reason -> original evidence extended; rejected receipt cannot become a new attempt; valid structural inventory alone cannot be called operational proof. No remaining material correction for the stated guarded paths. This is not an independent reviewer or host-wide security assessment.

## Verification and limits
Focused receipt tests cover disk failure, atomic replace interruption, real process exit, lost completion write, concurrent callers, wrong digest/target, corrupt receipt, path escape, delayed callback dedup/conflict, forbidden UNKNOWN reset, structural gate negatives, bootstrap retention and read-only recovery. New module has complete statement/branch coverage in its focused run; final counts and publication-gate disposition must be read from the linked PR/run and retained logs, not inferred from this prose.

Actual gateway local test:11520078-byte existing WAV SHA256 ebef7a3e491643c7143ebe3f8e636db13b2fc10853d53e558de749ca69edf4ec; logging write directory denied ->503; restored ->200 with same bytes; missing identity403; receipt survives gateway service restart. Synthetic upstream timeout ->UNKNOWN with native error type. Original backend reconciliation UPDATED_VERIFIED; original audio untouched; no paid request. HTTPS remains inactive under the original expired/invalid approval gate; no working HTTPS URL is claimed here.

Evidence roots: PROGRAMSTART task's enrolled external workspace retains focused, full-test, type, validation, drift and gate_safe logs. Audio owner evidence/https-downloads-20261222 retains native-approval-failure.json, linked original operation receipt, logging-failure-recovery-tests.json, receipt-logging-source-binding.json and live-logging-verification.json. Public source artifacts must omit mutable live ledger directories and private recordings.

## Complete-plan review, continuation and stopping
Plan and execution align: implement policy and existing guard -> test failures/recovery -> wire bootstrap/stage/read-only recovery -> qualify unchanged backend and changed gateway -> run owning repository publication gate -> publish exact candidate -> inspect CI/owner acceptance before claiming default adoption. Unknown effects recover originals; refused HTTPS call is not retried. A green local component is not universal completion. If acceptance fails, keep this same candidate and exact logs; continue machine-solvable corrections. No new global registry, daemon or prerequisite chain.

## Known-source retention
Manually checked10/10 scoped groups: user objective/authorization; owner/protocol identity; existing receipts/original call; exact implemented entry paths; state/recovery invariants; creation/stage inheritance; failure tests and corrections; deployment/source limitations; original/paid/Controller protections; acceptance and next action. Each appears above or in source/owner references. This is semantic coverage of the named source set, not all portfolio history. No deterministic retention verifier or independent-review provenance claimed. Rechallenge on changed policy, source/state machine, installed bytes, provider result or owner admission.

## Publication environment correction
Native CI logs showed the pinned Playwright browser installer rejects ubuntu26.04-x64 after ubuntu-latest advanced. Pin the existing PR/manual validation workflows and two generated validation/browser templates to supported ubuntu-24.04; retain every job and test. Linux local smoke used the documented Playwright host-platform override and actually passed. This changes runner placement, not gate strength, billing or any production host. Real hosted results remain separate acceptance evidence.

The inherited compatibility smoke also assumed USERJOURNEY exists in every generated project. Native Audio CI retained FileNotFoundError for that absent optional source. The template now selects attachment when the source exists and the supported no-attachment path otherwise; the same web factory dry-run remains exercised.
