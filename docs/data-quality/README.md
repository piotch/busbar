# NGED Embedded Capacity Register quality pilot

The pilot follows the August 2026 NGED ECR from the source CSV through to the prepared Parquet. The assessment shows the rule and evidence behind each result.

- [Interactive ECR assessment](ecr-preview/index.html)
- [Quality check register](check-register.html)
- [The Busbar ontology and quality checks](ontology-and-quality-checks.html)
- [Artefact provenance and reproduction](ecr-preview/provenance.md)
- [GitHub issue #18](https://github.com/piotch/busbar/issues/18)

After regenerating the assessment results, refresh the HTML and Markdown registers together.

```bash
python3 scripts/build_quality_check_register.py --write
python3 scripts/build_quality_check_register.py --check
uv run --locked python -m unittest discover -s scripts/tests
```
