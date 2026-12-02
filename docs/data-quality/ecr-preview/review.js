const query = document.querySelector("#query");
const review = document.querySelector("#review");
const note = document.querySelector("#filter-note");
const matrices = document.querySelector("#assessment-matrices");
const evidence = document.querySelector("#check-evidence");
const detail = document.querySelector("#check-detail");
const title = document.querySelector("#check-title");
const operators = ["NGED", "ENWL", "NPG", "SPEN", "SSEN", "UKPN"];
const reviewStatuses = new Set(["warning", "violation", "unassessed"]);
const ranks = { pass: 0, warning: 1, violation: 2 };
const groups = [];

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function groupStatus(checks) {
  return checks.reduce((worst, check) => {
    const rank = ranks[check.status];
    return rank !== undefined && (!worst || rank > ranks[worst.status]) ? check : worst;
  }, null);
}

function showCheck(check) {
  for (const button of matrices.querySelectorAll(".check-result")) {
    button.setAttribute("aria-pressed", String(button === check.button));
  }
  title.textContent = check.label;
  evidence.replaceChildren(check.badge.cloneNode(true), ...check.content.map(node => node.cloneNode(true)));
}

function openCheck(check) {
  showCheck(check);
  detail.scrollIntoView({ block: "nearest" });
}

function syncGroup(group, filtering = false) {
  const open = filtering || group.open;
  group.toggle.setAttribute("aria-expanded", String(open));
  for (const check of group.checks) check.row.hidden = !open || !check.matches;
}

function appendOperatorCells(row, ngedCell) {
  row.append(ngedCell);
  for (const operator of operators.slice(1)) {
    const cell = element("td", "Not assessed", "unassessed");
    cell.setAttribute("aria-label", `${operator} not assessed`);
    row.append(cell);
  }
}

for (const stage of document.querySelector("#assessment-content").content.querySelectorAll(".stage")) {
  const section = element("section", null, "assessment matrix-stage");
  const heading = stage.querySelector("header").cloneNode(true);
  section.setAttribute("aria-labelledby", heading.querySelector("h2").id);
  const scroll = element("div", null, "scroll");
  scroll.tabIndex = 0;
  scroll.setAttribute("role", "region");
  scroll.setAttribute("aria-label", heading.querySelector("h2").textContent);
  const table = element("table");
  const head = element("thead");
  const headings = element("tr");
  for (const label of ["Checks", ...operators]) {
    const th = element("th", label, label === "NGED" ? "selected-col" : "");
    th.scope = "col";
    headings.append(th);
  }
  head.append(headings);
  const body = element("tbody");
  for (const object of stage.querySelectorAll(".object")) {
    const label = object.querySelector("summary strong").textContent;
    const hint = object.querySelector("summary span").textContent;
    const group = { open: false, checks: [], row: element("tr") };
    const th = element("th");
    th.scope = "row";
    group.toggle = element("button", null, "subcategory-toggle object-toggle");
    group.toggle.type = "button";
    group.toggle.setAttribute("aria-label", `Show or hide checks for ${label}`);
    const chevron = element("span", "›");
    chevron.setAttribute("aria-hidden", "true");
    group.toggle.append(chevron);
    const headingContent = element("div", null, "category-heading");
    headingContent.append(group.toggle, element("span", label));
    th.append(headingContent);
    group.row.append(th);
    const summaryCell = element("td");
    appendOperatorCells(group.row, summaryCell);
    body.append(group.row);
    for (const assertion of object.querySelectorAll(".assertion")) {
      const [summary, ...content] = assertion.children;
      const badge = summary.querySelector(".status");
      const check = {
        id: assertion.id,
        label: [...summary.childNodes].filter(node => node.nodeType === Node.TEXT_NODE)
          .map(node => node.textContent.trim()).join(" ").trim(),
        status: assertion.dataset.status,
        badge,
        content,
        matches: true,
        row: element("tr", null, "subcategory-row assertion-row"),
      };
      check.row.id = check.id;
      const checkHeading = element("th", check.label);
      checkHeading.scope = "row";
      check.row.append(checkHeading);
      const result = element("td");
      check.button = element("button", null, `cell check-result ${badge.classList[1]}`);
      check.button.type = "button";
      check.button.setAttribute("aria-controls", detail.id);
      check.button.setAttribute("aria-pressed", "false");
      check.button.setAttribute("aria-label", `NGED · ${badge.textContent} · ${check.label}`);
      check.button.append(element("strong", badge.textContent));
      check.button.addEventListener("click", () => openCheck(check));
      result.append(check.button);
      appendOperatorCells(check.row, result);
      group.checks.push(check);
      body.append(check.row);
    }
    const badges = element("div", null, "group-statuses");
    const worst = groupStatus(group.checks);
    const hasUnassessed = group.checks.some(check => check.status === "unassessed");
    if (worst) {
      badges.append(worst.badge.cloneNode(true));
      if (hasUnassessed) badges.append(element("span", "Partially assessed", "coverage-note"));
    } else if (hasUnassessed) {
      badges.append(element("span", "Not assessed", "status neutral"));
    } else {
      badges.append(element("span", "Observations only", "coverage-note"));
    }
    summaryCell.append(badges, element("p", hint, "group-hint"));
    group.toggle.setAttribute("aria-controls", group.checks.map(check => check.id).join(" "));
    group.toggle.addEventListener("click", () => {
      group.open = !group.open;
      syncGroup(group);
    });
    syncGroup(group);
    groups.push(group);
  }
  table.append(head, body);
  scroll.append(table);
  section.append(heading, scroll);
  matrices.append(section);
}

function filterAssertions() {
  const keyword = query.value.trim().toLowerCase();
  const filtering = Boolean(keyword || review.checked);
  let count = 0;
  for (const group of groups) {
    for (const check of group.checks) {
      check.matches = (!review.checked || reviewStatuses.has(check.status)) &&
        (!keyword || check.id.includes(keyword) || check.label.toLowerCase().includes(keyword));
    }
    const matches = group.checks.filter(check => check.matches).length;
    group.row.hidden = matches === 0;
    syncGroup(group, filtering);
    count += matches;
  }
  note.textContent = filtering ? `${count} ${count === 1 ? "match" : "matches"}` : "";
}

query.addEventListener("input", filterAssertions);
review.addEventListener("change", filterAssertions);

function openLinkedCheck() {
  const id = window.location.hash.slice(1);
  const group = groups.find(item => item.checks.some(check => check.id === id));
  if (!group) return;
  const check = group.checks.find(item => item.id === id);
  query.value = "";
  review.checked = false;
  group.open = true;
  filterAssertions();
  showCheck(check);
}

openLinkedCheck();
window.addEventListener("hashchange", openLinkedCheck);
