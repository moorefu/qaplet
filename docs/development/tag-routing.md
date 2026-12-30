# Local release-tag routing study

The normal push selector in .github/workflows/ci.yml includes v* except RC tags.
ci_tiers.py treats tag pushes as full, and verification_plan.py assigns the
release level. The historical commit for v0.3.0-alpha.2 predates independent
release admission. verification_runner.py reports a missing executor for
packaging.release_manifest on Linux and Windows. A blocked receipt is a real
failure, including when all other contracts pass. Preserve run 52065120164
and the separately authorized preview decision.

The run used 7,735 runner seconds, 2,336 seconds wall time and 32 seconds of
summed job queues. The five native jobs accounted for 6,488 runner seconds.
The macOS pair and Linux ARM64 alone used 3,641 seconds. Those jobs could
reuse a verified qualification on the exact authorized inputs. No measured
saving is claimed. The replacement smoke and manifest costs remain unknown.

scripts/tag_routing.py is a local classifier, disconnected from CI. It accepts
only an independently pinned receipt from a trusted verifier which has already
read the original run, plan, supplier archives, native receipts, required build,
and distribution bytes. Never take the pin from the new tag. Without that
trusted source, or on input drift, require full qualification and withhold
publication. This classifier neither authenticates a verifier nor runs Actions.

The workflow on a tag comes from its **target commit**. A later workflow on
main cannot repair an old tag. A future target must already include reviewed
routing before the tag is created. Until then, keep the current full path.
This candidate adds no workflows, triggers or permissions.

Run the classifier locally with an independent verifier receipt and pin:

```sh
python3 scripts/tag_routing.py --version "$TAG" --verified-receipt "$PROOF" \
    --external-pin "$PIN" --manifest "$MANIFEST" --attachments "$PUBLIC" \
    --main-run "$MAIN_RUN_JSON" --qualification-run "$QUALIFICATION_RUN_JSON"
```

Supply the archived Actions run responses for both the main push and the
qualification. Their digests, positive run IDs and attempts, repository,
workflow and head SHAs must match the approved inputs. The pull request
response names the product head, while its qualification receipts name the
test merge. The main push must name the release commit on main. Missing
originals always require full qualification.

The trusted receipt names the exact manifest SHA-256, ordered source commits,
qualification and product fingerprints. The verifier must check the original
bytes and source-bound generated files before issuing a receipt. Fingerprints
use compact key-sorted JSON in the field order in `inventory`. An attempt can
be reused only after completion and until the earliest applicable supplier or
evidence expiry. The classifier rehashes seven local public attachments and
checks the checksum list, SBOM, sources, notices, host receipts, two executable
identities, and qualification and main records. Historical default SDK versions
can differ from the product profile. An SDK-only rehearsal cannot stand in
for product admission. Exit zero selects verification work only.

For a future eligible preview, schedule one read-only Ubuntu verifier and two
native smoke consumers (Linux x64 and Windows x64). Each consumer must bind the
same ZIP and SDK, run a fresh pack, verify, run, compile, standalone and
external-host check, then submit its own receipt. Missing or failed tasks
remain blocking. Never grant release admission from a routing decision.

Before publication verify the tag and mainline ancestry, qualification expiry,
ordered parents, tree, recipe and profile, source-specific generated files,
manifest, licenses and SBOM. Verify internal digests and run fresh-extraction
application and SDK smoke on both systems. Reconfirm release-only contracts.
After publication anonymously fetch assets, compare hashes and rerun download
smoke. Stable admission remains separate. Do not edit past releases, skip
checks, or enable the proposed route without a trusted upstream verifier.

## Preview manifest executor candidate

The v0.3.0-alpha.3 tag used 7,733 runner seconds and 2,807 seconds of wall
time in run 52107140061. Both x64 release-manifest consumers lacked a real
executor. Preserve both historical failures. A new checkout can only replay
the archived plan locally. It cannot repair an earlier tag run.

The candidate adds a read-only compatibility executor to the existing
release contract on Windows and Linux x64. The ordinary tag selection,
semantic gate and stable publishing checks stay enabled. Configure a
review packet in an access-controlled private repository under the same
owner. Only the two native preview jobs and the independent gate stage it,
on an actual preview tag push. Set these repository variables outside the
tag source after independent review.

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
The current candidate does not remove any full verification jobs. A
future routing change needs separate approval and hosted evidence of
the cost and failure paths.

The local preview replay uses the ordinary producer and native receipt
checks on the original archives. Keep the SDK builds, isolated worker
and trace, page variants, Windows diagnostics, both network reports and
their original network kit, executed matrix and workload reports. Missing or inconsistent originals block reuse. Temporary storage
is bounded per archive and only SDK comparison and execution evidence
and the network kit are staged. The CLI version check is separate from
archive validation. Stable releases still require a separate stable contract.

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
the three existing run, artifact and pin variables to their approved values.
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
admission and remain blocked here. RC rehearsal stays on release.yml with its
existing full qualification requirement. Rehearsal results cannot pass this
contract. Local readers cannot issue live receipts.

### Retained Alpha.2 and Alpha.3 failures

Use a clean clone with the original tags, the first-parent main reference
and both qualified merge objects available locally. Supply CI with the
original tag artifact folders and attempts/ directory. ROOT for Alpha.2
contains admit-archive.json and archive/ with the frozen originals and public
directory. ROOT for Alpha.3 uses the approved layout above. Run separately on
Linux x64 and Windows x64, with TARGET set to linux-x64 or win-x64.

~~~sh
python3 -B scripts/preview_history.py --tag "$TAG" --target "$TARGET" \
  --ci "$CI" --root "$ROOT" --report "$NEW_REPORT"
~~~

For Alpha.3, append both arguments below to the command. These detached
originals stay outside the frozen review directory. PRODUCT_SDK is the
approved qaplet-sdk.zip. NETWORK_SUPPLY is the qualified run's offline-trial
ZIP identified by its original catalog.

~~~sh
  --product-sdk "$PRODUCT_SDK" --network-supply "$NETWORK_SUPPLY"
~~~

The reader checks the original failed gate and both blocked receipts from the
pinned provider ZIP. It checks the seven ecosystem attachments and frozen
admission for Alpha.2. For Alpha.3 it runs the SDK reader from the pinned tag
with the matching generated version files, keeping the stricter current
preview admission checks. Each host runs the verified CLI in a temporary
directory. Alpha.2 observations cover the version only. Alpha.3 also
performs a new local QJB pack, verify and run. A successful observation retains historical_gate=fail and cannot
replace an Actions receipt, grant qualification or permit publishing.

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
