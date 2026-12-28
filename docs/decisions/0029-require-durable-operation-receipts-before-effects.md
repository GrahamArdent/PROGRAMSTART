---
status: accepted
date: 2026-12-22
deciders: [Graham Hill]
consulted: []
informed: []
---

# 0029. Require Durable Operation Receipts Before Effects

<!-- DEC-027 -->

## Context and Problem Statement
A command rejected in a host approval layer never reaches machine logs. Delayed approval errors and interrupted effects must remain linked to their original identities instead of being flattened into generic failures or retried. The operator explicitly requested enforceable logging in PROGRAMSTART and newly created projects.

## Decision Drivers
- Reuse owner-native request receipts and recovery; no global logging service or new dispatch authority.
- Prevent effects when durable admission cannot be written.
- Keep UNKNOWN distinct from proven pre-execution rejection and verified business completion.
- Include mandatory route coverage and failure/recovery checks in new project generation.

## Considered Options
- Instructions alone: rejected; cannot prevent unlogged effects.
- A new universal logging platform: rejected; cannot intercept foreign host internals and duplicates owner receipts.
- A shared receipt guard in existing adapters plus bootstrap/stage validation: selected.

## Decision Outcome
Use scripts/programstart_operation_receipts.py in existing factory dispatch paths and adapt native receipts where already installed. Persist operation/input identity and DISPATCHED before calling. Lock cooperating writers, replace/fsync receipts atomically, preserve all original events, and hold uncertain submissions for read-only original-result recovery. Allow delayed observations to extend terminal evidence without reopening dispatch. RETURNED never certifies business success.

New project bootstrap emits required config/operation-receipts.json with an empty route inventory; scaffold, implementation-entry and release checks reject undeclared or missing adapter/test references. Existing inventories survive force bootstrap. CI must execute behavioral tests; file references establish only structural coverage. Explicitly disclose direct tools and third-party approval internals as uninstrumented unless their actual adapters are enrolled. This policy does not migrate existing owners or grant authority to retry, deploy, spend or publish elsewhere.

### Consequences
A failed receipt write refuses new guarded work; recovery reads remain available. Post-dispatch logging failure leaves a held original. Evidence uses sanitized references and native IDs instead of secrets or arbitrary response bodies. Host callbacks need their native provider surface; no server logger can prove an event that never arrived. Storage retention remains the owner’s responsibility; no automatic pruning or external collector is added.

## Confirmation
Test disk failure before dispatch, real process death, lost terminal write, duplicate/concurrent callers, changed original input, conflicting delayed callbacks, path escape, unknown reset refusal, and native rejection recovery. Exercise the existing log command with matching and wrong digest. Verify generated projects fail stage admission until coverage is declared, and existing owner inventories survive regeneration.

## Links
- [DEC-027](../../PROGRAMBUILD/DECISION_LOG.md)
- [Canonical rule](../../PROGRAMBUILD/PROGRAMBUILD_CANONICAL.md#durable-operation-receipts)
- [Challenge evidence](../acceptance/observations/2026-12-22-operation-receipt-enforcement.md)

### Source integration alignment — December 28, 2026

The existing factory source checks unreviewed hosted workflows before entering a
provider operation, and bootstrap/attachment/validation/publication reuse the same
workflow checker. No-workflow projects are valid zero-hosted starting points. This
adds a local resource precondition; it does not change the operation receipt schema,
DISPATCHED ordering, original IDs, UNKNOWN recovery or business acceptance rules.
The native repository Actions-disabled backstop must be qualified through the
existing creation/publication owner's administration route before first workflow
publication. This local source integration does not perform that settings effect
or claim that old pins and direct transports are instrumented.

Native Actions-disable uses the same Receipt implementation with exact repository
ID and desired state. Unknown submissions recover by readback without another
PUT; a verified original that is later re-enabled is not replayed. The creator
returns only after native disabled-state readback. This does not weaken original
creation receipts, protected publisher admission or source merge requirements.
