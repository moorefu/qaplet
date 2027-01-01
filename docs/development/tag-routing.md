# Preview tags and evidence

The workflow at the **tag target** controls the run. [CI selection](ci.md)
keeps full release verification. On alpha and beta tags, the two x64
consumers and the independent gate also verify the approved preview.
[The local classifier](ci-history.md#local-routing-study) has no role in Actions.
[Replaying a failure](ci-history.md#historical-observations) preserves its original verdict.

## Evidence boundaries

The catalog executor for packaging.release_manifest is preview_tag.py verify.
Both native targets record the independently selected supplier run and artifact
IDs, approval digest, original manifest, checksum list, SBOM, product ZIP and
private SDK identities. The final gate opens its own copy of the approved
inputs, replays the originals, checks the invocation and compares these
identities. A missing producer, missing approval, unrelated tag checkout or
changed source blocks this contract. The reviewed digest is the trust anchor.
The workflow does not issue that digest or upload a review package.

Only alpha and beta tags select preview staging. Stable tags require their own
admission and remain blocked here. The separate release.yml rehearsal
requires full qualification. Rehearsal results cannot pass this
contract. Local readers cannot issue live receipts.

[Supplier](#supplier-and-qualification) · [Beta inventory](#beta-desktop-inventory) · [Preflight](#before-tagging)

## Supplier and qualification

[ci.yml](../../.github/workflows/ci.yml) stages the supplier only on eligible
preview pushes. Configure the review packet in an access-controlled private
repository under the same owner. Set these variables after independent review.

* QAPLET_PREVIEW_RUN_ID identifies the successful supplier dispatch.
* QAPLET_PREVIEW_ARTIFACT_ID identifies its immutable Actions artifact.
* QAPLET_PREVIEW_PIN is the independently reviewed SHA-256 of
  PREVIEW-ADMISSION.json. Never derive this value in the consumer job.
* QAPLET_PREVIEW_ORIGIN is a JSON object. Record the supplier's full
  `repository`, numeric `repository_id` and `workflow_id`, exact 40-character
  `commit` and the provider archive's lowercase `sha256`. Read them from the
  approved supplier run and compare the downloaded ZIP independently.
  The archive digest and the admission pin refer to different files.

Use a short-lived Actions read-only secret named `QAPLET_PREVIEW_READ`
scoped to the one private repository. Do not put credentials in the
packet, commands or logs. Grant access only for the release window and
revoke it afterwards. The protected source for the supplier is a reviewed
commit on its main branch. Dispatch `.github/workflows/preview-supplier.yml`
once. The first attempt must succeed and produce `preview-<pin>`. A rerun,
expired artifact, changed source or missing permission blocks retrieval.

The private artifact root holds PREVIEW-ADMISSION.json, RELEASE-MANIFEST.json,
the exact builder.py as inert evidence, the approved public inventory in
public/, the product qaplet-sdk.zip and original metadata in
ci/attempts/RUN-ATTEMPT/. Keep both sets of GitHub run, job and artifact
catalog JSON, plan and gate. Omit ci/RUN/ from this transport. Each tag
reader retrieves those seven archives directly under the product
repository's own read token. It checks the immutable IDs, sizes, SHA-256
digests and expiry against the reviewed manifest and provider, then
replays the same original files as the offline preflight. Keep the
review directory under runner temporary storage outside uploaded results.
Missing provider originals block reuse even if a local copy survives.

On the exact two-parent release
commit on main, dispatch Semantic verification with delivery_intent
qualification and platform_scope all before tagging. Use that commit as
qualified_merge_commit as well as release_commit. The dispatch has an
empty diff base, the release commit as artifact head and the job
"workflow_dispatch evidence". Keep the independent main push with its
first-parent base and "push evidence" job. The second parent remains the
product source. A three-host PR or Darwin-only run cannot supply this proof.
Earlier five-host PR plans without platform_scope retain their separate
test merge, product head and required build identity.

For offline preflight, retain both verification plans, evidence bundles, the qualified SDK,
offline-trial and main portable
supply ZIPs. Keep the independently approved qaplet-sdk.zip at package root.
Each of the three SDK ZIPs must match its own recorded digest. Compare every
member with the product SDK, allowing only source_commit in sdk/manifest.json
to vary between the recorded sources.
Never upload the private supplier packet or the independent SDK to public
Actions storage. The ordinary qualification SDK remains a separate CI
verification input. The independent archive grants no right to redistribute it.

Only a desktop preview with admitted external GUI receipts can use this
profile. Both native hosts check --version and use the admitted CLI to pack,
verify and run a small JavaScript application. The gate independently builds
the expected QJB in Python and compares digests for the package and command
output. Host SDK tests and GUI qualification retain their own requirements. The material authenticates the original qualification through the
independent admission pin. It does not grant publication authority.
Expired inputs, missing objects, changed recipes or mismatched commits
block reuse. Obtain fresh qualification and re-admission in that case.
Routing changes require separate approval and hosted evidence of cost and failure paths.

The local preview replay uses the ordinary producer and native receipt
checks on the original archives. Keep the SDK builds, isolated worker
and trace, page variants, Windows diagnostics, both network reports and
their original network kit, executed matrix and workload reports. Missing or inconsistent originals block reuse. Temporary storage
is bounded per archive and only SDK comparison and execution evidence
and the network kit are staged. The CLI version check is separate from
archive validation. Stable releases still require a separate stable contract.

## Beta desktop inventory

The application ZIP contains Desktop Console. Beta also requires the
Desktop Starter and Data Explorer ZIPs. Bind Windows GUI evidence for
`desktop`, `starter` and `data-explorer` to the corresponding
`qaplet`, `desktop-starter` and `data-explorer` archive names.
For a Beta preview,
record the same explicit JSON boolean `include_toolbox` in the manifest and
the independently approved admission. When true, include the versioned
Toolbox ZIP in both inventories and its matching Windows GUI evidence.
When false, omit all three. A missing flag, mismatched inventory, stray ZIP
or incomplete GUI record blocks admission. Alpha desktop inputs keep their
original required Toolbox coverage. The ecosystem Alpha.2 replay has its
own frozen inventory. A replay cannot authorize a new release.

Commit only the boolean `include_toolbox` in
`scripts/catalog/preview-packaging.json` before building. Read the bare
SemVer from the release commit's root `VERSION`. The checkout must match
the committed bytes. Both preview inputs must declare the exact same
version with a single leading `v`. The private SDK uses the bare version
and ABI 1. The initial Beta.1 policy keeps Toolbox separate. Changing it
requires qualifying the new source tree. Hash the exact committed file
bytes into `build_recipe.packaging_sha256` and the independent approval's
`packaging_sha256`. Each new `external_windows_gui` record binds
`application`, `attachment` and `sha256` to its own approved ZIP.
The frozen inventory adds only the internal SDK and the product README
to the approved payload set. The public checksum list is a separate
output. The immutable Alpha.3 observation uses its original GUI digest.

The detached reader checks both CLI profile matrices and all recorded
version outputs against the approved product version. Ordinary builds
continue to enforce the current Network version. A future version bump
still requires its own product and Windows Offline validation. Aggregate
readback compares the saved invocation with both exact workflow paths
and the target receipt, allowing Windows path separators.

## Before tagging

The read-only `release.yml` rehearsal accepts the selected commit's bare
`version`. The proposed `tag` is optional. When supplied it must equal
`v` followed by that exact version. A dispatch on an existing tag must
also match its name and target commit. A branch rehearsal needs no Git
tag. Run `python3 scripts/version.py --check-tag "$TAG"` to compare a
proposed tag with the checkout without creating a ref.

Before creating an alpha or beta tag, use a clean checkout of the intended
mainline release commit on both x64 hosts. Fetch the qualified merge object
and origin/main beforehand. Stage the reviewed originals exactly as the
workflow would. Set QAPLET_PREVIEW_ROOT to the staged directory, and set
the run, artifact and pin variables above to their approved values.
The additional origin binding and read access are for hosted staging.
Restore ci/RUN/ locally using the same selected provider ZIPs. On each
host run the following command with the proposed version (including v),
linux-x64 or win-x64, and a fresh report outside the originals.

~~~sh
python3 -B scripts/preview_preflight.py --version "$VERSION" --target "$TARGET" --report "$REPORT"
~~~

Investigate any blocked result before tagging. Compare source, admission,
supplier IDs, inventory and CLI digests across the two observations. Confirm
the staged bytes and IDs correspond to the actual hosted artifact and that
repository variables match. The offline command cannot check hosted access,
repository variables or artifact download availability. It creates no tag,
requires no Actions identity and cannot issue a passing release receipt.
The live gate still checks the real tag and execution context independently.
