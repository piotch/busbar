"""Build the public check register from the checked-in pilot assessments."""
import argparse
import re
from html import escape
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs/data-quality"


def markdown_cell(value):
    return value.replace("|", r"\|").replace("\n", " ").strip()


def table(headers, rows):
    return "\n".join(
        "| " + " | ".join(markdown_cell(value) for value in row) + " |"
        for row in (headers, ["---"] * len(headers), *rows)
    )


def ecr_tables(render=table):
    html = (DOCS / "ecr-preview/index.html").read_text(encoding="utf-8")
    template = html.split('<template id="assessment-content">', 1)[1].split("</template>", 1)[0]
    root = ElementTree.fromstring(f"<root>{template}</root>")
    sections = []
    identifiers = set()
    for stage in root.findall("section"):
        rows = []
        for group in stage.findall("details"):
            label = group.findtext("summary/strong")
            for check in group.findall("details"):
                key = check.attrib["id"]
                if key in identifiers:
                    raise ValueError(f"Duplicate assertion ID: {key}")
                identifiers.add(key)
                badge = check.find("summary/span")
                fields = {
                    paragraph.findtext("strong"): "".join(paragraph.itertext()).removeprefix(
                        paragraph.findtext("strong") or ""
                    ).strip()
                    for paragraph in check.findall("p")
                }
                rows.append([
                    f"[`{key}`](ecr-preview/index.html#{key})",
                    label,
                    (badge.tail or "").strip(),
                    fields["Rule"],
                    fields["Basis"],
                ])
        sections.append((stage.findtext('header/h2'), render(
            ["Assertion ID and result", "Group", "Check", "Rule", "Basis"], rows,
        )))
    return sections


def markdown_register():
    parts = [
        "# Busbar quality check register",
        "This register lists the stable assertion IDs used by the NGED ECR pilot. "
        "Follow the result links for the assessed edition, measured population, outcome and exceptions.",
        "The executable rules live in the pilot scripts. This register is generated from the checked-in "
        "ECR assessment page. After regenerating those results, refresh this file with "
        "`python3 scripts/build_quality_check_register.py --write` to update both formats.",
        "## Embedded Capacity Register",
        "NGED, August 2026. Source checks use the published CSV. Transformed-data checks use the "
        "same delivery and its prepared Parquet. [Execution and artefact provenance](ecr-preview/provenance.md) · "
        "[Source checks](../../scripts/nged_ecr_published.py) · "
        "[Transformation checks](../../scripts/nged_ecr_transformed.py)",
        *(f"### {heading}\n\n{content}" for heading, content in ecr_tables()),
    ]
    return "\n\n".join(parts) + "\n"

def inline_html(value):
    tokens = re.compile(r"\[([^\]]+)\]\(([a-zA-Z0-9._/#-]+)\)|`([^`]+)`")
    pieces = []
    start = 0
    for match in tokens.finditer(value):
        pieces.append(escape(value[start:match.start()]))
        if match[3]:
            pieces.append(f"<code>{escape(match[3])}</code>")
        else:
            pieces.append(f'<a href="{escape(match[2])}">{inline_html(match[1])}</a>')
        start = match.end()
    pieces.append(escape(value[start:]))
    return "".join(pieces)


def html_table(headers, rows):
    heading = "".join(f'<th scope="col">{escape(value)}</th>' for value in headers)
    body = []
    for key, *cells in rows:
        content = "".join(f"<td>{inline_html(value)}</td>" for value in cells)
        body.append(f'<tr><th scope="row">{inline_html(key)}</th>{content}</tr>')
    return f'<div class="scroll"><table><thead><tr>{heading}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def html_register():
    ecr = "\n".join(
        f'<section class="assessment register-table"><h3>{escape(title)}</h3>{content}</section>'
        for title, content in ecr_tables(html_table)
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Quality check register · Busbar</title>
<link rel="stylesheet" href="style.css">
<style>
.register-intro p {{ max-width: 70ch; }}
.register-controls {{ display: flex; flex-wrap: wrap; align-items: center; gap: .55rem 1rem; margin-bottom: 1.6rem; }}
.register-controls input {{ font: inherit; padding: .5rem .7rem; border: 1px solid #a9bdb4; border-radius: 7px; width: min(100%, 22rem); }}
#register-count, .edition-caption {{ color: var(--muted); font-size: .85rem; }}
.register-table {{ margin: .7rem 0 1.4rem; overflow: hidden; }}
.register-table h3 {{ padding: .75rem 1rem; font-size: .97rem; }}
.register-table table {{ min-width: 850px; table-layout: auto; font-size: .86rem; }}
.register-table th, .register-table td {{ padding: .7rem .8rem; vertical-align: top; }}
.register-table thead th {{ width: auto; }}
.register-table tbody th {{ position: static; text-align: left; background: #f5f8f6; }}
.register-table code {{ overflow-wrap: anywhere; font-size: .78rem; }}
.register-table tr[hidden] {{ display: none; }}
</style>
</head>
<body>
<header class="mast"><div class="shell mast-inner"><span class="brand"><i aria-hidden="true"></i> Busbar</span><a href="ecr-preview/index.html#methodology">Quality assessment</a></div></header>
<main class="shell">
<section class="intro register-intro">
<h1>Quality check register</h1>
<p>Find each assertion by its ID, group or rule. Follow its result link to see the file assessed, the outcome and the evidence.</p>
</section>
<div class="register-controls"><label for="register-query">Search checks</label><input id="register-query" type="search" placeholder="Identifier, field, rule…"><span id="register-count" role="status"></span></div>
<section aria-labelledby="ecr-title">
<h2 id="ecr-title">Embedded Capacity Register</h2><p class="edition-caption">NGED · August 2026</p>
{ecr}
</section>
<footer><span>Busbar · Quality methodology</span><a href="ontology-and-quality-checks.html">Ontology and quality checks</a></footer>
</main>
<script>
const input = document.querySelector("#register-query");
const count = document.querySelector("#register-count");
const rows = [...document.querySelectorAll("tbody tr")];
function filterRows() {{
  const query = input.value.trim().toLowerCase();
  let visible = 0;
  for (const row of rows) {{
    row.hidden = !row.textContent.toLowerCase().includes(query);
    if (!row.hidden) visible++;
  }}
  count.textContent = `${{visible}} of ${{rows.length}} checks`;
}}
input.addEventListener("input", filterRows);
filterRows();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="Update the Markdown and HTML registers")
    mode.add_argument("--check", action="store_true", help="Fail if the checked-in registers are stale")
    args = parser.parse_args()
    outputs = {"check-register.md": markdown_register(), "check-register.html": html_register()}
    if args.write:
        for name, content in outputs.items():
            (DOCS / name).write_text(content, encoding="utf-8")
    elif args.check:
        for name, content in outputs.items():
            path = DOCS / name
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                parser.error(f"{name} is stale. Run with --write to regenerate both registers.")
    else:
        print(outputs["check-register.md"], end="")


if __name__ == "__main__":
    main()
