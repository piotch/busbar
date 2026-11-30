const categories = [
  ["Delivery conformance", "Does the delivery match what was announced, such as the expected files and profiles?"],
  ["Completeness", "Are the expected values or references present where they apply?"],
  ["Technical validity", "Can the file and its values be read in the expected format and type?"],
  ["Business validity", "Do values make sense for what they represent and how the data will be used?"],
  ["Consistency", "Do related values agree, and do references point to the expected objects or files?"],
];
const subcategories = {
  "Delivery conformance": [
    ["Package contents", ["package"]],
    ["Edition identification", ["profile"], "Area and scenario metadata are outside this check."],
  ],
  Completeness: [
    ["Required associations", ["terminal-equipment", "terminal-node"]],
    ["Required attributes", [], "No attribute completeness checks are included in this assessment."],
  ],
  "Technical validity": [
    ["File readability", ["rdf-xml"]],
    ["Value types and formats", ["voltage-number"]],
  ],
  "Business validity": [
    ["Line lengths", ["positive-line-length"]],
    ["Transformer ratings", ["positive-transformer-voltage", "positive-transformer-power", "transformer-voltage-order"]],
    ["Equipment classifications", [], "Classification against the applicable vocabulary has not been assessed."],
  ],
  Consistency: [
    ["References within EQ", ["local-equipment-target", "local-node-target"]],
    ["Electrical assemblies", ["distinct-ac-line-ends", "transformer-terminal-owner"]],
    ["Cross-profile consistency", ["case-dependencies"], "Object-level references across profiles have not been assessed."],
  ],
};
const gradeLabels = { green: "Pass", amber: "Review", red: "Below threshold", neutral: "Not assessed" };
const severity = ["neutral", "green", "amber", "red"];
const format = new Intl.NumberFormat("en-GB");
const edition = document.querySelector("#edition");
const matrix = document.querySelector("#matrix");
const detail = document.querySelector("#detail");
let activeCategory = "Business validity";
const expandedCategories = new Set(categories.map(([key]) => key));

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function gradeOf(metrics) {
  return metrics.reduce((worst, metric) =>
    severity.indexOf(metric.colour) > severity.indexOf(worst) ? metric.colour : worst, "neutral");
}

function groupsFor(report, key) {
  const metrics = report.metrics.filter(metric => metric.category === key && metric.id !== "official-shacl");
  return subcategories[key].map(([title, ids, coverage]) => ({
    title,
    coverage,
    metrics: metrics.filter(metric => ids.includes(metric.id)),
  }));
}

function categoryGrade(groups) {
  return gradeOf(groups.map(group => ({ colour: gradeOf(group.metrics) })));
}

function resultList(metrics) {
  const list = node("ul");
  for (const metric of metrics) {
    const item = node("li");
    const measured = metric.colour && metric.colour !== "not-assessed" && metric.total;
    const result = measured ? `${format.format(metric.passed)} / ${format.format(metric.total)}` : "Not assessed";
    item.append(node("strong", result), document.createTextNode(` · ${metric.rule}`));
    if (metric.reason) item.append(document.createTextNode(` ${metric.reason}`));
    if (metric.note) item.append(document.createTextNode(` ${metric.note}`));
    list.append(item);
  }
  return list;
}

function summary(metrics, key) {
  const lookup = Object.fromEntries(metrics.map(metric => [metric.id, metric]));
  if (key === "Business validity") {
    const length = lookup["positive-line-length"];
    const zero = length.note.match(/^([\d,]+)/)[1];
    return `${zero} zero-length segments / ${format.format(length.total)}`;
  }
  const text = {
    "Delivery conformance": lookup.package?.total ? `${lookup.package.passed} delivery cases verified` : "Expected EQ profile declared",
    Completeness: `${format.format(lookup["terminal-equipment"]?.total)} terminals checked`,
    "Technical validity": "RDF/XML readable",
    Consistency: `${format.format((lookup["local-equipment-target"]?.passed ?? 0) + (lookup["local-node-target"]?.passed ?? 0))} terminal links resolved`,
  };
  return text[key];
}

function showDetail() {
  const report = reports[edition.value];
  const groups = groupsFor(report, activeCategory);
  const grade = categoryGrade(groups);
  const heading = activeCategory;
  detail.replaceChildren(
    node("span", gradeLabels[grade], `status ${grade}`),
    node("h2", `${heading} · NGED East Midlands`),
  );
  if (activeCategory === "Business validity") {
    detail.append(node("p", "A route using a segment recorded as zero may understate distance. Check those segments before using the model for length-based analysis."));
  }
  const groupedDetail = node("div", null, "subcategory-list");
  for (const group of groups) {
    const grade = gradeOf(group.metrics);
    const section = node("section", null, "subcategory");
    const header = node("div", null, "subcategory-heading");
    header.append(node("h3", group.title), node("span", gradeLabels[grade], `status ${grade}`));
    section.append(header);
    if (group.metrics.length) section.append(resultList(group.metrics));
    if (group.coverage) section.append(node("p", group.coverage, "subcategory-coverage"));
    groupedDetail.append(section);
  }
  detail.append(groupedDetail);
  if (activeCategory === "Business validity") {
    const official = report.metrics.find(metric => metric.id === "official-shacl");
    if (official) detail.append(node("p", `Official EQ profile conformance (SHACL) · ${official.reason}`, "subcategory-coverage"));
  }
  for (const button of matrix.querySelectorAll(".cell")) {
    button.setAttribute("aria-pressed", String(button.dataset.category === activeCategory));
  }
}

function subgroupRows(groups, index) {
  return groups.map((group, groupIndex) => {
    const grade = gradeOf(group.metrics);
    const row = node("tr", null, "subcategory-row");
    row.id = `subcategory-${index}-${groupIndex}`;
    const title = node("th", group.title);
    title.scope = "row";
    const cell = node("td");
    cell.append(node("span", gradeLabels[grade], `subcategory-status ${grade}`));
    row.append(title, cell);
    for (let column = 0; column < 5; column++) row.append(node("td", "Not assessed", "unassessed"));
    return row;
  });
}

function draw() {
  const report = reports[edition.value];
  document.querySelector("#scope").textContent = "NGED East Midlands · Existing network · Pilot assessment";
  const path = edition.value === "current" ? "../pilot-eq-2026/" : "../pilot-eq/";
  document.querySelector("#json").href = path + "report.json";
  document.querySelector("#rdf").href = path + "assessment.ttl";
  matrix.replaceChildren();
  for (const [index, [key, definition]] of categories.entries()) {
    const metrics = report.metrics.filter(metric => metric.category === key);
    const groups = groupsFor(report, key);
    const grade = categoryGrade(groups);
    const row = node("tr", null, index === 0 ? "category-row" : "category-row tooltip-above");
    const heading = node("th");
    heading.scope = "row";
    const help = node("span", null, "category-help");
    const trigger = node("button", key, "definition-trigger");
    trigger.type = "button";
    const tooltip = node("span", definition, "definition-tooltip");
    tooltip.id = `category-definition-${index}`;
    tooltip.setAttribute("role", "tooltip");
    trigger.setAttribute("aria-describedby", tooltip.id);
    trigger.addEventListener("click", () => {
      help.classList.remove("definition-dismissed");
      help.classList.add("definition-open");
    });
    help.addEventListener("focusout", () => help.classList.remove("definition-open"));
    help.addEventListener("keydown", event => {
      if (event.key === "Escape") {
        help.classList.remove("definition-open");
        help.classList.add("definition-dismissed");
      }
    });
    help.addEventListener("pointerleave", () => help.classList.remove("definition-dismissed"));
    trigger.addEventListener("blur", () => help.classList.remove("definition-dismissed"));
    help.append(trigger, tooltip);
    const groupRows = subgroupRows(groups, index);
    const toggle = node("button", null, "subcategory-toggle");
    toggle.type = "button";
    toggle.append(node("span", "›"));
    toggle.firstChild.setAttribute("aria-hidden", "true");
    toggle.setAttribute("aria-label", `${key} subcategories`);
    toggle.setAttribute("aria-controls", groupRows.map(row => row.id).join(" "));
    const syncExpansion = () => {
      const open = expandedCategories.has(key);
      toggle.setAttribute("aria-expanded", String(open));
      for (const row of groupRows) row.hidden = !open;
    };
    toggle.addEventListener("click", () => {
      if (expandedCategories.has(key)) expandedCategories.delete(key);
      else expandedCategories.add(key);
      syncExpansion();
    });
    syncExpansion();
    const headingContent = node("div", null, "category-heading");
    headingContent.append(toggle, help);
    heading.append(headingContent);
    const cell = node("td");
    const button = node("button", null, `cell ${grade}`);
    button.type = "button";
    button.dataset.category = key;
    button.setAttribute("aria-controls", "detail");
    button.append(node("strong", gradeLabels[grade]), node("small", summary(metrics, key)));
    button.addEventListener("click", () => {
      activeCategory = key;
      showDetail();
    });
    cell.append(button);
    row.append(heading, cell);
    for (let index = 0; index < 5; index++) row.append(node("td", "Not assessed", "unassessed"));
    matrix.append(row, ...groupRows);
  }
  showDetail();
}
edition.addEventListener("change", draw);
draw();
