const state = {
  classes: [],
  filter: "all",
  query: "",
  detail: null,
};

const STATUS_LABEL = {
  open: "Open",
  almost_full: "Almost full",
  full: "Full",
};

const catalogView = document.querySelector("#view-catalog");
const detailView = document.querySelector("#view-detail");
const cards = document.querySelector("#cards");
const summary = document.querySelector("#summary");
const detailRoot = document.querySelector("#detail");
const toastNode = document.querySelector("#toast");
const addDialog = document.querySelector("#add-dialog");
const addForm = document.querySelector("#add-form");
const addError = document.querySelector("#add-error");

let toastTimer = 0;

function toast(message, kind) {
  toastNode.textContent = message;
  toastNode.dataset.kind = kind || "ok";
  toastNode.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toastNode.hidden = true;
  }, 4200);
}

async function api(path, options = {}) {
  const opts = { ...options };
  if (opts.body && typeof opts.body !== "string") {
    opts.headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
    opts.body = JSON.stringify(opts.body);
  }
  const response = await fetch(path, opts);
  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }
  if (!response.ok) {
    let message = "Something went wrong. Try again.";
    if (data && typeof data.detail === "string") message = data.detail;
    else if (data && Array.isArray(data.detail)) {
      message = data.detail.map((item) => item.msg).filter(Boolean).join(" ");
    }
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return data;
}

function seatLine(course) {
  const filled = `${course.enrolled} of ${course.capacity} seats filled`;
  if (course.seats_remaining === 0) return `${filled} · no seats remaining`;
  if (course.seats_remaining === 1) return `${filled} · 1 seat remaining`;
  return `${filled} · ${course.seats_remaining} seats remaining`;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function meter(course) {
  const bar = el("div", `meter ${course.status}`);
  bar.setAttribute("role", "meter");
  bar.setAttribute("aria-valuemin", "0");
  bar.setAttribute("aria-valuemax", String(course.capacity));
  bar.setAttribute("aria-valuenow", String(course.enrolled));
  bar.setAttribute("aria-label", "Seats filled");
  const fill = document.createElement("span");
  const pct = course.capacity === 0 ? 100 : Math.round((course.enrolled / course.capacity) * 100);
  fill.style.width = `${Math.min(pct, 100)}%`;
  bar.append(fill);
  return bar;
}

function counts() {
  const tally = { all: state.classes.length, open: 0, almost_full: 0, full: 0, enrolled: 0, remaining: 0 };
  for (const course of state.classes) {
    tally[course.status] += 1;
    tally.enrolled += course.enrolled;
    tally.remaining += course.seats_remaining;
  }
  return tally;
}

function renderFilters() {
  const tally = counts();
  for (const button of document.querySelectorAll(".chip")) {
    const key = button.dataset.filter;
    const label = key === "all" ? "All" : STATUS_LABEL[key];
    button.textContent = `${label} ${tally[key]}`;
    button.setAttribute("aria-pressed", key === state.filter ? "true" : "false");
  }
}

function visibleClasses() {
  const query = state.query.trim().toLowerCase();
  return state.classes.filter((course) => {
    if (state.filter !== "all" && course.status !== state.filter) return false;
    if (!query) return true;
    const haystack = `${course.name} ${course.instructor} ${course.location} ${course.schedule}`.toLowerCase();
    return haystack.includes(query);
  });
}

function renderCatalog() {
  renderFilters();
  const tally = counts();
  const noun = tally.all === 1 ? "class" : "classes";
  summary.textContent = tally.all
    ? `${tally.all} ${noun} · ${tally.enrolled} enrolled · ${tally.remaining} seats still open`
    : "No classes yet.";

  cards.replaceChildren();
  const list = visibleClasses();
  if (!list.length) {
    cards.append(el("p", "empty", state.classes.length ? "No classes match that filter." : "Add a class to open the catalog."));
    return;
  }
  for (const course of list) {
    const card = el("article", `card ${course.status}`);
    const top = el("div", "card-top");
    top.append(el("p", "meta", course.instructor));
    top.append(el("span", `pill ${course.status}`, STATUS_LABEL[course.status]));
    card.append(top);
    const heading = el("h2");
    const link = el("a", null, course.name);
    link.href = `#/classes/${course.id}`;
    heading.append(link);
    card.append(heading);
    card.append(el("p", "meta", `${course.schedule} · ${course.location}`));
    card.append(meter(course));
    card.append(el("p", "quiet", seatLine(course)));
    card.append(el("span", "card-link", "View roster"));
    cards.append(card);
  }
}

function renderDetail() {
  const course = state.detail;
  detailRoot.replaceChildren();
  if (!course) return;
  document.title = `${course.name} · ClassCap`;

  const copy = el("div", "panel detail-copy");
  const top = el("div", "detail-top");
  top.append(el("p", "meta", course.instructor));
  top.append(el("span", `pill ${course.status}`, STATUS_LABEL[course.status]));
  copy.append(top);
  copy.append(el("h2", null, course.name));
  copy.append(el("p", "meta", `${course.schedule} · ${course.location}`));
  copy.append(meter(course));
  copy.append(el("p", "quiet", seatLine(course)));
  const description = el("p", "description", course.description);
  copy.append(description);

  const signupPanel = el("form", "panel stack");
  signupPanel.id = "signup-form";
  signupPanel.append(el("h3", null, "Sign up"));
  const nameLabel = el("label", null, "Student name");
  const nameInput = document.createElement("input");
  nameInput.name = "student_name";
  nameInput.required = true;
  nameInput.maxLength = 120;
  nameInput.autocomplete = "name";
  nameLabel.append(nameInput);
  const emailLabel = el("label", null, "Email or student ID");
  const emailInput = document.createElement("input");
  emailInput.name = "email";
  emailInput.required = true;
  emailInput.maxLength = 200;
  emailInput.autocomplete = "email";
  emailInput.placeholder = "name@students.example or S-10482";
  emailLabel.append(emailInput);
  signupPanel.append(nameLabel, emailLabel);
  const signupError = el("p", "form-error");
  signupError.hidden = true;
  signupPanel.append(signupError);
  const signupButton = el("button", "button primary", "Sign up");
  signupButton.type = "submit";
  signupPanel.append(signupButton);
  if (course.status === "full") {
    nameInput.disabled = true;
    emailInput.disabled = true;
    signupButton.disabled = true;
    signupPanel.append(el("p", "full-note", "This class is full. Drop a student from the roster to free a seat."));
  }

  signupPanel.addEventListener("submit", async (event) => {
    event.preventDefault();
    signupError.hidden = true;
    signupButton.disabled = true;
    try {
      state.detail = await api(`/api/classes/${course.id}/signups`, {
        method: "POST",
        body: { student_name: nameInput.value, email: emailInput.value },
      });
      toast(`${nameInput.value.trim()} is signed up for ${course.name}.`);
      await refreshClasses();
      renderDetail();
    } catch (error) {
      if (error.status === 409) {
        toast(error.message, "error");
        try {
          state.detail = await api(`/api/classes/${course.id}`);
          await refreshClasses();
          renderDetail();
        } catch {
          signupError.textContent = error.message;
          signupError.hidden = false;
          signupButton.disabled = false;
        }
        return;
      }
      signupError.textContent = error.message;
      signupError.hidden = false;
      signupButton.disabled = false;
    }
  });

  const rosterPanel = el("section", "panel");
  const rosterHead = el("div", "card-top");
  rosterHead.append(el("h3", null, "Roster"));
  rosterHead.append(el("p", "meta", String(course.enrolled)));
  rosterPanel.append(rosterHead);
  const roster = el("ul", "roster");
  if (!course.signups.length) {
    roster.append(el("li", "quiet", "No students yet. The first signup takes seat 1."));
  }
  for (const signup of course.signups) {
    const row = el("li", "roster-row");
    const who = el("div");
    who.append(el("strong", null, signup.student_name));
    who.append(el("span", null, signup.email));
    const drop = el("button", "button danger", "Drop");
    drop.type = "button";
    drop.addEventListener("click", async () => {
      const ok = window.confirm(`Drop ${signup.student_name} from ${course.name}? Their seat opens immediately.`);
      if (!ok) return;
      drop.disabled = true;
      try {
        state.detail = await api(`/api/signups/${signup.id}`, { method: "DELETE" });
        toast(`${signup.student_name} was dropped. One seat is open.`);
        await refreshClasses();
        renderDetail();
      } catch (error) {
        toast(error.message, "error");
        drop.disabled = false;
      }
    });
    row.append(who, drop);
    roster.append(row);
  }
  rosterPanel.append(roster);

  const capPanel = el("form", "panel stack");
  capPanel.append(el("h3", null, "Seat cap"));
  capPanel.append(el(
    "p",
    "hint",
    `${course.enrolled} enrolled. The cap can be ${course.enrolled} or higher, and it can't go past 500.`,
  ));
  const capRow = el("div", "cap-row");
  const capInput = document.createElement("input");
  capInput.type = "number";
  capInput.min = "1";
  capInput.max = "500";
  capInput.required = true;
  capInput.value = String(course.capacity);
  capInput.setAttribute("aria-label", "Seat cap");
  const capButton = el("button", "button", "Update cap");
  capButton.type = "submit";
  capRow.append(capInput, capButton);
  const capError = el("p", "form-error");
  capError.hidden = true;
  capPanel.append(capRow, capError);
  capPanel.addEventListener("submit", async (event) => {
    event.preventDefault();
    capError.hidden = true;
    capButton.disabled = true;
    try {
      state.detail = await api(`/api/classes/${course.id}`, {
        method: "PATCH",
        body: { capacity: Number(capInput.value) },
      });
      toast(`${course.name} now caps at ${state.detail.capacity} seats.`);
      await refreshClasses();
      renderDetail();
    } catch (error) {
      capError.textContent = error.message;
      capError.hidden = false;
      capButton.disabled = false;
    }
  });

  const side = el("div", "stack");
  side.append(signupPanel, capPanel);
  const layout = el("div", "detail");
  layout.append(copy, side, rosterPanel);
  detailRoot.append(layout);
}

async function refreshClasses() {
  state.classes = await api("/api/classes");
}

async function showCatalog() {
  document.title = "ClassCap";
  detailView.hidden = true;
  catalogView.hidden = false;
  try {
    await refreshClasses();
    renderCatalog();
  } catch (error) {
    summary.textContent = error.message;
  }
}

async function showDetail(id) {
  catalogView.hidden = true;
  detailView.hidden = false;
  detailRoot.replaceChildren(el("p", "summary", "Loading class…"));
  try {
    state.detail = await api(`/api/classes/${id}`);
    renderDetail();
  } catch (error) {
    toast(error.message, "error");
    location.hash = "#/";
  }
}

async function route() {
  const match = location.hash.match(/^#\/classes\/(\d+)$/);
  if (match) await showDetail(Number(match[1]));
  else await showCatalog();
}

document.querySelectorAll(".chip").forEach((button) => {
  button.addEventListener("click", () => {
    state.filter = button.dataset.filter;
    renderCatalog();
  });
});

document.querySelector("#search").addEventListener("input", (event) => {
  state.query = event.target.value;
  renderCatalog();
});

document.querySelector("#add-class-btn").addEventListener("click", () => {
  addError.hidden = true;
  addForm.reset();
  addForm.capacity.value = "12";
  addDialog.showModal();
});

function closeAdd() {
  addDialog.close();
}

document.querySelector("#add-close").addEventListener("click", closeAdd);
document.querySelector("#add-cancel").addEventListener("click", closeAdd);
addDialog.addEventListener("click", (event) => {
  if (event.target === addDialog) closeAdd();
});

addForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  addError.hidden = true;
  const form = new FormData(addForm);
  const body = {
    name: form.get("name"),
    instructor: form.get("instructor"),
    schedule: form.get("schedule"),
    location: form.get("location"),
    description: form.get("description"),
    capacity: Number(form.get("capacity")),
  };
  try {
    const created = await api("/api/classes", { method: "POST", body });
    addDialog.close();
    toast(`${created.name} is on the catalog.`);
    location.hash = `#/classes/${created.id}`;
  } catch (error) {
    addError.textContent = error.message;
    addError.hidden = false;
  }
});

window.addEventListener("hashchange", () => {
  route();
});

route();
