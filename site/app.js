"use strict";

const byId = id => document.getElementById(id);
const file = "https://github.com/JovenQvQ/personalized-agent/blob/main/";
function element(tag, text = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

const blocks = [[540, 555], [570, 600], [585, 630], [660, 720]];
const busyInputs = [...document.querySelectorAll("#tools input[type=checkbox]")];
const time = n => String(Math.floor(n/60)).padStart(2, "0") + ":" + String(n%60).padStart(2, "0");
const interval = ([start, end]) => time(start) + "-" + time(end);
const tasks = ["Review the latest results", "Verify counts against the source", "Draft three progress bullets", "Rehearse the update"];
const completed = tasks.map((task, i) => {
  const label = element("label", task);
  const input = element("input");
  input.type = "checkbox";
  label.prepend(input);
  byId("steps").append(label);
  return input;
});

function display(label, title, reason, trace) {
  byId("result-label").textContent = label;
  byId("result").textContent = title;
  byId("reason").textContent = reason;
  byId("evidence").textContent = trace;
  byId("visual").replaceChildren();
}
function call(name, args, observation) {
  return name + "(" + JSON.stringify(args) + ")\n→ " + JSON.stringify(observation, null, 2);
}

function schedule() {
  const minutes = Number(byId("duration").value);
  const busy = blocks.filter((_, i) => busyInputs[i].checked);
  byId("minutes").textContent = minutes + " min";
  byId("duration").setAttribute("aria-valuetext", minutes + " minutes");
  // Mirror earliest_slot in personal_agent/tools.py. Blocks are already sorted.
  let cursor = 540;
  for (const [start, end] of busy) {
    if (cursor + minutes <= start) break;
    cursor = Math.max(cursor, end);
  }
  const fits = cursor + minutes <= 720;
  const args = {start: "09:00", end: "12:00", busy: busy.map(interval), minutes};
  const result = fits ? {status: "ok", start: time(cursor), end: time(cursor + minutes)} : {status: "no_fit"};
  const reason = !fits ? "No continuous gap is long enough. Shorten the focus time or remove a busy interval." :
    cursor === 540 ? "The first " + minutes + " minutes of the window are free." :
    "Earlier gaps are too short. The first " + minutes + "-minute block starts when the busy interval ends at " + time(cursor) + ".";
  display("Earliest available time", fits ? result.start + "–" + result.end : "No opening", reason,
    call("find_slot", args, result));

  const bar = element("div", "", "track");
  const ticks = element("div", "", "ticks");
  for (let t = 540; t < 720; t += 15) {
    const occupied = busy.some(([a, b]) => a <= t && t < b);
    const selected = fits && cursor <= t && t < cursor + minutes;
    const cell = element("i", "", occupied ? "busy" : selected ? "active" : "");
    cell.title = time(t) + "–" + time(t + 15) + (occupied ? " Busy" : selected ? " Selected" : " Free");
    bar.append(cell);
  }
  for (const hour of [540,600,660,720]) ticks.append(element("span", time(hour)));
  const key = element("div", "", "key");
  key.append(element("i", "", "active"), "Selected", element("i", "", "busy"), "Busy", element("i"), "Free");
  byId("visual").append(bar, ticks, key);
}

let fact = null, nextId = 1;
function memory() {
  const enabled = byId("access").checked;
  const draft = byId("preference").value;
  const canRead = enabled && fact;
  byId("save").disabled = !enabled || fact?.value === draft;
  byId("save").textContent = canRead ? (fact.value === draft ? "Saved" : "Approve edit") : "Approve & save";
  byId("forget").disabled = !canRead;
  const source = canRead ? "M" + fact.id + ".v" + fact.revision : "";
  const lookup = canRead ? {status: "ok", sources: [{id: source, text: "Report format: " + fact.value}]} :
    {status: "no_match", sources: []};
  const trace = enabled ? call("search", {query: "format"}, lookup) :
    "Project memory is disabled. With no attached notes, search is unavailable. No call ran.";
  display("Recall in a new chat", canRead ? fact.value : enabled ? "No saved preference" : "Memory is off",
    !enabled ? "Enable access to this sample project to review and save a fact. Turning access off hides any saved fact." :
    !fact ? "The draft is visible to you. Approve it before the assistant can retrieve it." :
    draft === fact.value ? "The assistant can now cite the approved preference. Forget it to remove the record." :
    "The assistant sees the last approved version until you approve this edit.", trace);
  if (canRead) byId("visual").append(element("code", "[" + source + "] Report format"));
}
byId("save").onclick = () => {
  if (!byId("access").checked) return;
  fact = {id: fact ? fact.id : nextId++, revision: fact ? fact.revision + 1 : 1, value: byId("preference").value};
  memory();
};
byId("forget").onclick = () => { fact = null; memory(); };

function planning() {
  const remaining = tasks.filter((_, i) => !completed[i].checked);
  const done = tasks.length - remaining.length;
  const plan = {status: "ok", title: "Prepare a research update", remaining, completed: done, total: tasks.length};
  display("Next step", remaining[0] || "All steps complete", done + " of " + tasks.length +
    " complete. Only your checkmarks change progress.", call("read_plan", {}, plan));
  const bar = element("div", "", "track");
  completed.forEach(input => bar.append(element("i", "", input.checked ? "active" : "")));
  byId("visual").append(bar);
}

const demos = {
  tools: {render: schedule, lab: 1, code: "tools", reset() {
    byId("duration").value = 45;
    busyInputs.forEach((input, i) => { input.checked = i === 1; });
  }},
  memory: {render: memory, lab: 5, code: "store", reset() {
    fact = null;
    nextId = 1;
    byId("access").checked = false;
    byId("preference").selectedIndex = 0;
  }},
  planning: {render: planning, lab: 7, code: "tools", reset() {
    completed.forEach(input => { input.checked = false; });
  }}
};
let selected = "tools";
const tabs = [...document.querySelectorAll("[data-demo]")];
function showDemo(name) {
  selected = name;
  const demo = demos[name];
  for (const button of tabs) {
    const active = button.dataset.demo === name;
    button.setAttribute("aria-pressed", String(active));
    byId(button.dataset.demo).hidden = !active;
  }
  byId("trace").open = false;
  byId("related").href = "#lab-" + demo.lab;
  byId("related").textContent = "Explore Lab " + demo.lab + " →";
  byId("implementation").href = file + "personal_agent/" + demo.code + ".py";
  byId("trace").querySelector("summary").textContent = name === "memory" ? "Inspect lookup" : "Inspect tool trace";
  demo.render();
}
for (const tab of tabs) tab.onclick = () => {
  showDemo(tab.dataset.demo);
  history.replaceState(null, "", "#" + selected);
};
document.querySelector(".inputs").oninput = () => demos[selected].render();
byId("reset").onclick = () => { demos[selected].reset(); showDemo(selected); };

// The quiz is an in-memory companion to the terminal course. The test in
// tests/test_site_lessons.py compares every choice and answer with labs/course.py.
const answers = new Map();
let current = LESSONS[0];
const number = n => String(n).padStart(2, "0");
function group(n) {
  return n <= 2 ? "Foundations" : n <= 9 ? "Agent algorithms" : n <= 17 ? "Language models" : "Systems & capstone";
}
function listLessons(reveal = false) {
  const catalog = byId("catalog");
  const top = catalog.scrollTop;
  const query = byId("filter").value.trim().toLowerCase();
  catalog.replaceChildren();
  let lastGroup;
  for (const entry of LESSONS) {
    const track = group(entry.id);
    const index = ["lab", entry.id, number(entry.id), track, entry.title, entry.question].join(" ").toLowerCase();
    if (!index.includes(query)) continue;
    if (lastGroup !== track) catalog.append(element("strong", track));
    lastGroup = track;
    const item = element("button", entry.title);
    item.prepend(element("span", number(entry.id)));
    item.setAttribute("aria-current", String(entry === current));
    if (answers.has(entry.id)) {
      item.dataset.answered = "true";
      item.setAttribute("aria-label", "Lab " + entry.id + ", " + entry.title + ", answered");
    }
    item.onclick = () => {
      showLesson(entry.id);
      history.replaceState(null, "", "#lab-" + entry.id);
      byId("lesson-title").focus({preventScroll:true});
      if (matchMedia("(max-width: 840px)").matches) byId("lesson").scrollIntoView();
    };
    catalog.append(item);
  }
  if (!catalog.childElementCount) catalog.append(element("p", "No matching labs. Try a different topic.", "small"));
  catalog.scrollTop = top;
  const active = catalog.querySelector("[aria-current=true]");
  if (reveal && active) {
    const dy = active.getBoundingClientRect().top - catalog.getBoundingClientRect().top;
    if (dy < 0 || dy + active.offsetHeight > catalog.clientHeight) catalog.scrollTop += dy - 40;
  }
}
function grade() {
  const choice = answers.get(current.id);
  const right = current.correct;
  for (const [i, button] of [...byId("choices").children].entries()) {
    button.classList.toggle("correct", !!choice && i+1 === right);
    button.classList.toggle("miss", i+1 === choice && choice !== right);
    button.setAttribute("aria-pressed", String(i+1 === choice));
  }
  const feedback = choice === right ? "Correct. " : "The correct answer is " + "ABC"[right-1] + ". ";
  byId("feedback").textContent = choice ? feedback + current.explanation : "";
  byId("progress").textContent = answers.size + " of " + LESSONS.length + " answered";
}
function showLesson(id) {
  current = LESSONS[id - 1];
  byId("topic").textContent = "Lab " + number(id) + "  /  " + (current.torch ? "PyTorch · CPU" : "Python · Standard library");
  byId("lesson-title").textContent = current.title;
  byId("question").textContent = current.question;
  byId("choices").replaceChildren();
  current.choices.forEach((value, i) => {
    const button = element("button", value);
    button.prepend(element("span", "ABC"[i]));
    button.onclick = () => { answers.set(id, i+1); grade(); listLessons(); };
    byId("choices").append(button);
  });
  byId("guide").href = file + current.guide;
  byId("source").href = file + current.source;
  byId("next").firstChild.nodeValue = id === LESSONS.length ? "First lab " : "Next lab ";
  grade();
  listLessons(true);
}
byId("filter").oninput = () => listLessons();
byId("next").onclick = () => {
  byId("filter").value = "";
  showLesson(current.id % LESSONS.length + 1);
  history.replaceState(null, "", "#lab-" + current.id);
  byId("lesson-title").focus({preventScroll:true});
  byId("lesson").scrollIntoView({block: "nearest"});
};

const local = byId("local");
byId("open-local").onclick = () => {
  byId("copy-command").querySelector("span").textContent = "Copy commands";
  local.showModal();
};
local.querySelector(".close").onclick = () => local.close();
byId("copy-command").onclick = async () => {
  const label = byId("copy-command").querySelector("span");
  try {
    await navigator.clipboard.writeText(byId("command").textContent);
    label.textContent = "Copied";
  } catch {
    const range = document.createRange();
    range.selectNodeContents(byId("command"));
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    label.textContent = "Selected for manual copy";
  }
};

const nav = document.querySelectorAll('nav a[href^="#"]');
function markSection() {
  let active = "#overview";
  for (const id of ["playground","labs"]) {
    if (byId(id).getBoundingClientRect().top <= innerHeight * .35) active = "#" + id;
  }
  for (const link of nav) {
    if (link.hash === active) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  }
}
function navigate() {
  const hash = location.hash.slice(1);
  const entry = LESSONS.find(row => "lab-" + row.id === hash);
  if (Object.hasOwn(demos, hash)) {
    showDemo(hash);
    byId("playground").scrollIntoView();
  } else if (entry) {
    byId("filter").value = "";
    showLesson(entry.id);
    byId("labs").scrollIntoView();
  }
}
for (const demo of Object.values(demos)) demo.reset();
byId("filter").value = "";
showDemo("tools");
showLesson(1);
navigate();
markSection();
window.addEventListener("hashchange", navigate);
window.addEventListener("scroll", markSection, {passive:true});
for (const link of document.querySelectorAll(".pin, #related")) {
  link.onclick = event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    history.pushState(null, "", link.hash);
    navigate();
  };
}
