# Local acceptance bootstrap — source-only PROGRAMSTART candidate

Status: source release adoption under DEC-027. The application-owned EN caller is\nnatively qualified; gate activation still requires the exact release candidate\nand provider policy readback. Historical source-bootstrap boundaries below remain\nproof history, not a claim that the new grant or qualification is pending.

Graham authorized source-only App-publisher and isolated EN-verifier work on December28,2026.
The first source package is tested under that existing isolated source exception;
it does not need its own not-yet-existing native check to run. The source admission
record binds the exact committed implementation and current PR282 inputs. It
always records native_publish_admitted=false and installed_bootstrap_admitted=false.

## Components and trust boundary

scripts/programstart_isolated_verifier.py runs the selected immutable recipe in
the existing user systemd manager and installed bubblewrap. It requires separate
candidate, recipe/runtime and control-state locations; hashes the selected verifier,
recipe and runtime; clears inherited environment; hides operator credentials and
control receipts; disables network, nested user namespaces and capabilities; uses
PID/mount/user namespaces and a bounded cgroup (4GiB,256 tasks,200% CPU, maximum1800s).
The private tmpfs at /tmp is not the shared host temporary directory. The sole
B108 annotation documents that static-analysis false positive; the repository's
security policy is unchanged. Only selected Python runtime directories, including
their verified narrow interpreter alias, are mounted from the operator home.

The trusted caller stages exact source and owns the recipe. The result is produced
outside candidate mounts after the unit completes and source/runtime/recipe
currentness checks pass. Dispatch intent, original unit name, log and atomic control
result use the existing operation-receipt mechanism. A timeout/uncertain unit result
retains its original identity; do not blindly start another unit. PID namespaces and
control-group cleanup must be qualified against surviving mutators.

Candidate execution still runs candidate test code. Process isolation and authentic
execution are not proof against every malicious test/plugin fabricating its own
test artifacts, nor independent-host evidence. Source review, accepted recipe/
grading, caller admission and any stronger project acceptance remain necessary.
This source-only implementation cannot grant installation, product or release acceptance.

scripts/programstart_app_publisher.py is the fixed native-check consumer for the
future existing protected provider. It accepts no key, token file, arbitrary
repository, command or success JSON. Its API capability must be supplied by the
actually admitted protected GitHub App client. No credential loader/registration,
HTTP listener, polling daemon, new queue or generic sudo/broker route is added here.
Native API/client installation and protected-key custody are not implemented or
claimed by this source package.

The separate policy_observer is the incumbent admitted owner read for repository
Actions-disabled state and immutable repository ID. GitHub's Actions-permissions
administration read is not assumed available to the minimally scoped App. The App
receives no Administration permission merely to perform that check. Before every
check consequence, current repository/PR head/live main base and Actions=false must
match. No check result enables or dispatches Actions.

Creation and completion have separate original receipts. Recovery uses the same
external_id/native check ID and every check page with filter=all. UNKNOWN is read
back, never replayed. Wrong issuer/head, duplicate originals, conflicting terminal
result, stale inputs or unobserved completion holds. Post-effect reads do not make
these multiple GitHub calls atomic; an observed race remains unaccepted.
No source-only Result or worker-authored dictionary is eligible for native publication.

## Native bootstrap remains separately gated

config/programstart-local-acceptance-app-manifest.json is a proposal only:
a private App with Checks:write, Contents:read, Pull requests:read and metadata:read,
no event subscriptions or active receiver. This is a permission/manual-registration
proposal, not a submit-ready manifest-handshake client (that flow also needs a
qualified hook URL and registration callback). Initial installation must be restricted
to PROGRAMSTART1195262978 and token grants narrowed accordingly.
config/programstart-local-acceptance-bootstrap.json leaves App/installation IDs null
and native publication/installation false.

The current user exception admits source/test work, including a pinned read-only
bootstrap disposition. It cannot mint a protected runtime admission, new credential
grant or native acceptance. Source bootstrap can be resolved without claiming those.
The exact first installed package needs current EN/release and Secrets owner admission
through their existing signed/pinned routes; it must not self-approve with its own new
check. Do not change installer trust or use #648, its originals, ae54 or the held pair.
If that existing lane cannot admit the exact new profile, retain its concrete gate.

After that admission and a genuine native positive/negative/recovery qualification,
the previously authorized conditional PROGRAMSTART gate migration can proceed.
Keep required PR/up-to-date/admin and force-push/deletion protections. Read back the
new check issuer, exact head and native policy. Same-host isolation does not replace
independent-host/browser/native/product/release proof required by an actual owner.

## Verification and preservation

Run tests/test_programstart_app_publisher.py and
tests/test_programstart_isolated_verifier.py for consumer guards, fake-provider
recovery, scope denials and verifier failure cases. Provider cases
are synthetic; they create no native green status. The EN native canaries and
PR282 source suite use the actual installed sandbox with no hosted Actions.
Raw operator evidence retains all initial failures, corrected runs and exact hashes.
Do not restamp earlier unisolated test evidence as new isolated acceptance.

Keep hosted Actions blocked. Preserve useful GCRM run52187674136 and #648 custody.
This candidate is a bounded source capability, not global future-project adoption.


## Adopted source and operator route — DEC-027

Graham approved App6436167, installation198629336, PROGRAMSTART1195262978 only,
with Checks:write, Contents:read, Pull requests:read and Metadata:read.
The keyless expiring-token client was qualified on EN as an application-owned
readonly package, with private0700/0600 refresh custody outside candidate mounts.
No shared/root EN installation, Secrets broker profile or Controller648 runtime
is changed. Original source-only admission records remain historical originals.

The existing Publisher now takes an explicit positive pull_request identity and
checks the provider's returned PR number as well as exact repository/head/base,
open/main-target state and Actions:false. The admitted caller selects/stages the
candidate, pins verifier/recipe/runtime and owns the protected original witness;
the candidate cannot submit success JSON or choose provider routes.

Native source acceptance must execute the complete gate_safe-equivalent recipe
under the existing verifier: frozen prequalified runtime, hygiene/drift over the
committed base diff, actual hook checks, full source tests, aggregate validation
and strict docs. Runtime provisioning is a separate trusted preparation step.
A pytest-only qualification does not become release adoption by changing its label.
The CLI operator is the current trigger; no webhook receiver or unattended scheduler
is installed or claimed. Future source candidates use the same reviewed caller,
explicit PR/head/base/original-operation inputs and current owner authority.

The required source check may become EN Local Acceptance/App6436167 only after
the release candidate has current native success and the owner approves migration.
Required strict/admin/review policy survives. Actions stays disabled; every workflow
job remains held, dispatch refuses, and no nonzero hosted budget is admitted.
The normal and recovery caller share EN/disk/kernel/network/GitHub; cold process
recovery is proven, not host-reboot or off-host disaster recovery.


### Keep failure probes off release heads

An intentional failed check can make GitHub report an otherwise qualified source
head as unstable; the existing guarded merge consumer correctly refuses that state.
Native qualification check names other than EN Local Acceptance now require the
actual provider PR to be draft. Normal release publishing remains the fixed named
source check. Keep retained failure/recovery evidence on its original head; never
relabel a failed check or manufacture an empty retry commit to obtain clean state.
Reuse valid original failure proof. If new failure publishing must be qualified,
use an explicitly owned nonrelease draft target before selecting the release head.
The operator client should reject an intentional probe on a ready PR before execution;
the publisher independently refuses its provider consequence as a backstop.
