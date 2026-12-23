// Shared helpers and all communication with the server. api.js
const $ = (id) => document.getElementById(id);

async function api(path, { method = "GET", body, blob = false } = {}) {
  const headers = {};
  const token = localStorage.getItem("token");
  if (token) headers.Authorization = `Bearer ${token}`;

  if (body && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(path, { method, headers, body });
  } catch {
    throw new Error("Cannot reach the server.");
  }

  if (response.status === 401 && path !== "/auth/login") logout();

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(typeof error.detail === "string" ? error.detail : "Request failed.");
  }
  if (blob) return response.blob();
  return response.status === 204 ? null : response.json();
}

function logout() {
  localStorage.clear();
  location.href = "index.html";
}

// Page guard for convenience only; the server must check roles itself.
function requireRole(...roles) {
  if (!localStorage.getItem("token") || !roles.includes(localStorage.getItem("role"))) {
    logout();
    return;
  }
  const labels = { owner: "Owner", warden: "Warden", resident: "Tenant" };
  const name = localStorage.getItem("name") || "";
  $("user-name").textContent = `${name} (${labels[localStorage.getItem("role")]})`;
  $("logout-btn").addEventListener("click", logout);
}

function showMessage(text, isError = false, id = "page-message") {
  const box = $(id);
  box.textContent = text;
  box.classList.toggle("error", isError);
}

// Runs a task and shows any error on the page.
async function run(task) {
  try {
    await task();
  } catch (error) {
    showMessage(error.message, true);
  }
}

// textContent is used everywhere so user input is never run as HTML.
function button(label, onClick) {
  const element = document.createElement("button");
  element.type = "button";
  element.textContent = label;
  element.addEventListener("click", () => run(async () => {
    element.disabled = true;
    try {
      await onClick();
    } finally {
      element.disabled = false;
    }
  }));
  return element;
}

function fillTable(id, items, toCells) {
  const rows = items.map((item) => {
    const row = document.createElement("tr");
    for (const value of toCells(item)) {
      const cell = document.createElement("td");
      cell.append(...[value].flat().map((v) => v ?? "-"));
      row.append(cell);
    }
    return row;
  });
  if (!rows.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 10;
    cell.textContent = "Nothing to show.";
    row.append(cell);
    rows.push(row);
  }
  $(id).replaceChildren(...rows);
}

function fillList(id, items, toParts) {
  const rows = items.map((item) => {
    const row = document.createElement("li");
    row.append(...[toParts(item)].flat());
    return row;
  });
  if (!rows.length) {
    const row = document.createElement("li");
    row.textContent = "Nothing to show.";
    rows.push(row);
  }
  $(id).replaceChildren(...rows);
}

function onSubmit(formId, handler, successText) {
  $(formId).addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.target;
    const submit = form.querySelector("[type=submit]");
    run(async () => {
      submit.disabled = true;
      try {
        const result = await handler(new FormData(form), form);
        form.reset();
        showMessage(typeof successText === "function" ? successText(result) : successText);
      } finally {
        submit.disabled = false;
      }
    });
  });
}