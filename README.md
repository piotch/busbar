<p align="center">
  <img src="docs/images/busbar.png" alt="Busbar logo" width="240">
</p>

<h1 align="center">Busbar</h1>

**Research in progress, not a production data service.**

Busbar is ReferenceWorks' research into UK electricity grid open data. It links two
things that are usually kept apart:

- **the grid**: what exists on the network, in CIM/LTDS terms where they exist;
- **the documents**: what publishers release (catalogues, registers, LTDS CIM files)
  and what we hold of it.

So one can ask, for example: *which files do I need to build a substation table,
and do we hold them?*, *what changed in the DNO catalogues this week?*, or *what is
wrong in this publisher's latest release?*

**Start with [the model on one page](docs/model.md).**

## What is here

| Folder | What it holds |
|---|---|
| [`model/`](model/README.md) | The model: vocabulary, the graph built from our archive, the questions and rules that test it |
| [`docs/`](docs/) | [The model on one page](docs/model.md), [what we found in publishers' data](docs/producer-findings.md), and [reference notes](docs/reference/) on CIM/LTDS |
| [`conformance/ltds/`](conformance/ltds/README.md) | LTDS CIM files checked against the official SHACL constraints |
| `src/busbar/` | The collector: observes six DNO catalogues every day and archives what they list (declared in [model/data/reference.ttl](model/data/reference.ttl)) |
| [`ops/`](ops/vm-acquisition.md) | Running the collector on our VM, the SSEN/NGED relay and the GitHub workflow |
| `tests/` | The model's checks ([`test_model.py`](tests/test_model.py)), the collector's and the conformance runner's |

## Run

```bash
uv run python -m unittest discover -s tests       # all checks
uv run --extra s3 python model/build.py           # rebuild the graph (needs bucket access)
uv run --extra s3 python ops/tour_import.py       # list new files downloaded by Tour; --apply to archive them
```

## Standards

DCAT 3 and Dublin Core for publications, SPDX for checksums, PROV for dates of
observation, CSVW for table layouts, SKOS for concepts, DQV and Web Annotation for
data-quality findings, and the CIM/LTDS profiles published for Ofgem.

## Licence

Apache 2.0, see [LICENSE](LICENSE).
