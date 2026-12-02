# NGED Embedded Capacity Register assessment

- **Source CSV.** ECR AUG 2026 was the latest CSV listed when the NGED catalogue was checked on 2 December 2026. SHA-256 `d2b5606f15eb968f3f6cf2160338010bf0a038eac0820e8050cc7022c022e10a`. [NGED catalogue resource](https://connecteddata.nationalgrid.co.uk/api/3/action/resource_show?id=82a4ae83-77a3-4e7b-9060-8072ed96de9d)
- **Intermediate Parquet.** `nged_ecr.parquet`, SHA-256 `77a455426c9efc11cacb5a1325a39a1a0164557906242fcfccb37056d95561f4`. The pilot ran `intermediate_ecr.main("nged")` at Tour revision `6c27fee`, with a local inventory entry and a temporary output directory. It used the pipeline’s reader, conversions and schemas.
- **Checks.** All three existing Intermediate ECR test functions ran against this Parquet without failures or warnings. The loss of acceptance dates was observed by comparing values before and after conversion.

The static preview embeds the results of both sections for the pinned delivery.

## Reproduce the published-data checks

Run from the root of Busbar with the pinned CSV. The command renders the source section of the assessment. Replace the content between the published-check markers in `index.html` to refresh it.

```bash
python3 scripts/nged_ecr_published.py /path/to/nged_ecr_aug_2026.csv
python3 -m unittest discover -s scripts/tests -p test_nged_ecr_published.py
```

The expected headers and typed fields come from Tour's `NGEDEcr` integration schema. The CSV format and connection statuses come from NGED's catalogue description. Accepted display formats, presence of the registered capacity applicable to each status and the record-width check are Busbar pilot rules. The reader trims values for parsing and treats blanks, dashes, and explicit unavailable, inapplicable or redacted values as absent. Exceptions preserve the source text and data-record ordinal.

A group displays the most severe assessed result in the order Violation, Warning, Passed. Informational observations are visible on their own rows. A group with no scored result and at least one unassessed check is grey. Groups containing only observations carry an uncoloured label. The coverage label marks a group containing both assessed and unassessed checks.

## Reproduce the transformed-data checks

Run from the root of Busbar with the Python environment of the adjacent Tour checkout at revision `6c27fee`. The output directory should be dedicated to this run. Replace the content between the transformed-check markers in `index.html` with the rendered section.

```bash
PYTHONDONTWRITEBYTECODE=1 ../tour/.venv/bin/python -m scripts.nged_ecr_transformed \
  /path/to/nged_ecr_aug_2026.csv --tour ../tour --output /tmp/nged-ecr-pilot
```

| Pipeline step | Native entry point | Evidence in the assessment |
| --- | --- | --- |
| Source read and input schema | `workflows/etl/inventory_client.py` → `read_source_dataframe` → `NGEDEcr.validate` | Input accepted, numeric and date values preserved or lost, status and licence changes. The back-office uses the same schema; its separate database workflow is outside this replay. |
| Provider filter and transformations | `workflows/etl/intermediate_ecr.py` → `main("nged")` | Capacity threshold, three location normalizations, generated IDs and sequence counts. Provider branches for SPEN, NPG and ENW are inapplicable. |
| Output schema and prepared file | `IntermediateEcr` → Parquet writer and reader | Output accepted, file produced, record count and SHA-256. |
| Existing Parquet checks | `workflows/tests/intermediate/test_ecr.py` | All three native test functions are called with the one prepared Parquet. Counts are shown separately for ID presence, ID uniqueness, each capacity and each location level. The runner checks agreement with native failures or warnings. |

Conversion comparisons occur before the provider filter, in source order. The date comparison uses the calendar date because the output stores dates without times. The recorded example preserves the raw published value. The renderer is pinned to the validated source digest and Tour revision. No separate NGED-only ECR Parquet pytest was found at this revision. Matching to the substation reference data takes place after the assessed pipeline stage. Tests of other providers and tests on constructed examples carry no result for this delivery.

## Customer and site information and project sequence

The source assessment counts supplied, masked and otherwise unavailable customer names, site names and postcodes. On the prepared data, Busbar compares the normalized values on retained records with their source values, and reports missing and masked values separately. It also recomputes the zero-based sequence from the published workflow's group and sort keys and counts all records tied on the complete sort key. These are Busbar checks on the preparation workflow. Masking and ties are reported as information. The check concerns the sequence within this file, with ties following source order.

## Refresh the check register

After updating the ECR assessment HTML, run `python3 scripts/build_quality_check_register.py --write` from the repository root to regenerate the HTML and Markdown registers together. Run the same command with `--check` to detect stale copies.
