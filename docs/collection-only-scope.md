# Collect catalogue evidence; defer combined exports

## Decision

Scheduled catalogue acquisition now stops after durable archiving:

```text
Restore history → Capture each source independently → Archive artifacts/manifests
```

This is an explicit scope change to [issue #27](https://github.com/piotch/busbar/issues/27),
separate from the VM execution/deployment infrastructure in
[PR #30](https://github.com/piotch/busbar/pull/30). It replaces that issue's
requirements to automatically generate TriG/OWL exports and publish versioned
export sets after each collection. It does not redesign the observation model.

## Why

The immediate need is to collect catalogues reliably and retain their original
evidence. How to combine, query and present the catalogue history needs a clearer
use case before it becomes a required scheduled workload.

The existing full-history TriG builder holds the combined dataset in memory and
then loads another copy to validate serialization. During provisioning, an archive
with 214 observations and approximately 4.6 million successful snapshot triples
failed offline generation under both 2 GiB and 6 GiB hard memory limits. A
roughly 479 MiB output file is not a measure of its in-memory requirements.

Automatic export publication also accumulated 32 historical export sets using
approximately 8.4 GiB. Retention is tracked separately in
[issue #31](https://github.com/piotch/busbar/issues/31). Stopping publication does
not delete these existing objects or solve the manual builder's memory use.

## What remains authoritative

- Original response bytes under `objects/sha256/`, deduplicated by content hash.
- Unique observation manifests under `observations/`, including timestamps,
  success/failure, error details, provenance, artifact references and hashes.
- Comparison with the previous successful observation of each source; a failed
  capture does not replace that baseline.
- Per-source diagnostic capture summaries. VM runs retain these locally under
  `build/<run-id>/capture-summary.json`; GitHub runs attach them as artifacts.

All declared sources are still attempted independently. Successful and failed
observations are archived even if one source fails. Restore, any source capture,
or archive failure makes the overall collection fail. The archive retains its
integrity checks and conditional create-only write guarantees.

## What stops automatically

Neither `busbar observe` nor the legacy GitHub acquisition job invokes:

- `busbar build-observations`;
- `busbar build-ontology`;
- `busbar bucket publish`.

There is no hidden export fallback or automatic deletion. Existing exports remain
as they are. In particular, `exports/latest.json` no longer advances automatically:
it identifies a previously published derived export, not the latest acquisition
or a health check. Consumers must use manifests or collection outcomes for that.

The build and publication commands remain available for explicit manual use.
They keep their current behavior and resource requirements. This decision does
not implement streaming export, semantic deduplication, deltas or a new database.

CI tests, source/wheel package builds, declaration validation and trusted
merge-triggered deployment are unchanged. Resource limits, shared locking,
service-account isolation and staged handover are unchanged as well.

## Revised acceptance and rollout

1. Both acquisition paths restore, independently capture and durably archive only.
2. Successful collection requires restore, every source capture and archive to
   succeed; capture failures still allow archiving, and incomplete runs fail.
3. Diagnostic summaries and all original evidence/provenance remain available.
4. Tests prevent automatic export/publication from re-entering the collection
   path and preserve the existing archive/baseline behavior.
5. A target-VM collection trial must still establish source coverage, preservation,
   memory/runtime suitability and successful durable writes before timer handover.
   Removing the historical export is not proof that live collection is verified.
6. GitHub acquisition and the VM timer must not write the same prefix concurrently.

The scope-change PR is stacked on PR #30 so the behavior change can be reviewed
separately from infrastructure. The branch relationship is not a live cutover:
no deployment, schedule change or bucket cleanup follows merely from opening it.
The operator must use a release containing this scope change before treating
full-history export sizing as outside the collector's activation requirements.

See [VM setup and handover](vm-acquisition.md),
[GitHub acquisition](github-actions.md), and
[manual RDF exploration](source-tracking.md).
