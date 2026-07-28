const API = "/api/v1";

const state = {
  token: localStorage.getItem("dormservices_token"),
  me: null,
  organization: null,
  tickets: [],
  users: [],
  selectedTicket: null,
  toastTimer: null,
};

const statusLabels = {
  new: "Новая",
  assigned: "Назначена",
  in_progress: "В работе",
  resolved: "Решена",
  closed: "Закрыта",
};

const priorityLabels = {
  low: "Низкий",
  normal: "Обычный",
  high: "Высокий",
  critical: "Критический",
};

const categoryLabels = {
  plumbing: "Сантехника",
  electrical: "Электрика",
  internet: "Интернет",
  cleaning: "Уборка",
  furniture: "Мебель",
  access: "Доступ",
  other: "Другое",
};

const roleLabels = {
  admin: "Администратор объекта",
  dispatcher: "Комендант / диспетчер",
  technician: "Исполнитель",
  requester: "Житель / гость",
};

const eventLabels = {
  ticket_created: "Заявка создана",
  ticket_updated: "Параметры заявки изменены",
  comment_added: "Добавлен комментарий",
};

const nextManagerStatuses = {
  new: ["closed"],
  assigned: ["in_progress", "new", "closed"],
  in_progress: ["resolved", "assigned"],
  resolved: ["closed", "in_progress"],
  closed: ["new"],
};

const elements = {
  authView: document.querySelector("#auth-view"),
  dashboardView: document.querySelector("#dashboard-view"),
  loginTab: document.querySelector("#login-tab"),
  registerTab: document.querySelector("#register-tab"),
  loginPanel: document.querySelector("#login-panel"),
  registerPanel: document.querySelector("#register-panel"),
  loginForm: document.querySelector("#login-form"),
  registerForm: document.querySelector("#register-form"),
  ticketList: document.querySelector("#ticket-list"),
  ticketSearch: document.querySelector("#ticket-search"),
  statusFilter: document.querySelector("#status-filter"),
  priorityFilter: document.querySelector("#priority-filter"),
  categoryFilter: document.querySelector("#category-filter"),
  ticketDialog: document.querySelector("#ticket-dialog"),
  ticketForm: document.querySelector("#ticket-form"),
  userDialog: document.querySelector("#user-dialog"),
  userForm: document.querySelector("#user-form"),
  passwordDialog: document.querySelector("#password-dialog"),
  passwordForm: document.querySelector("#password-form"),
  detail: document.querySelector("#ticket-detail"),
  detailBadges: document.querySelector("#detail-badges"),
  detailContent: document.querySelector("#detail-content"),
  toast: document.querySelector("#toast"),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatDate(value, withTime = false) {
  if (!value) return "—";
  return new Intl.DateTimeFormat("ru-RU", {
    day: "numeric",
    month: "short",
    year: "numeric",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  }).format(new Date(value));
}

function formatError(payload, fallback) {
  if (Array.isArray(payload?.detail)) {
    return payload.detail.map((item) => item.msg).join(". ");
  }
  return payload?.detail || fallback;
}

function showToast(message, isError = false) {
  clearTimeout(state.toastTimer);
  elements.toast.textContent = message;
  elements.toast.classList.toggle("is-error", isError);
  elements.toast.hidden = false;
  state.toastTimer = setTimeout(() => {
    elements.toast.hidden = true;
  }, 4200);
}

function setFormBusy(form, busy) {
  const submit = form.querySelector('[type="submit"]');
  if (!submit) return;
  if (!submit.dataset.label) submit.dataset.label = submit.textContent;
  submit.disabled = busy;
  submit.textContent = busy ? "Подождите…" : submit.dataset.label;
}

async function request(path, { method = "GET", body, authenticated = true } = {}) {
  const headers = { Accept: "application/json" };
  let requestBody;

  if (authenticated && state.token) {
    headers.Authorization = `Bearer ${state.token}`;
  }
  if (body instanceof URLSearchParams) {
    headers["Content-Type"] = "application/x-www-form-urlencoded";
    requestBody = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    requestBody = JSON.stringify(body);
  }

  const response = await fetch(`${API}${path}`, {
    method,
    headers,
    body: requestBody,
  });

  const payload = response.status === 204 ? null : await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && authenticated) {
      logout(false);
    }
    throw new Error(formatError(payload, `Ошибка ${response.status}`));
  }
  return payload;
}

function switchAuthTab(tab) {
  const isLogin = tab === "login";
  elements.loginTab.classList.toggle("is-active", isLogin);
  elements.loginTab.setAttribute("aria-selected", String(isLogin));
  elements.registerTab.classList.toggle("is-active", !isLogin);
  elements.registerTab.setAttribute("aria-selected", String(!isLogin));
  elements.loginPanel.hidden = !isLogin;
  elements.registerPanel.hidden = isLogin;
}

function setAuthenticated(authenticated) {
  elements.authView.hidden = authenticated;
  elements.dashboardView.hidden = !authenticated;
}

function saveToken(token) {
  state.token = token;
  localStorage.setItem("dormservices_token", token);
}

function logout(showMessage = true) {
  state.token = null;
  state.me = null;
  state.organization = null;
  state.tickets = [];
  state.users = [];
  state.selectedTicket = null;
  localStorage.removeItem("dormservices_token");
  localStorage.removeItem("incidenthub_token");
  elements.detail.hidden = true;
  setAuthenticated(false);
  if (showMessage) showToast("Вы вышли из системы");
}

function transliterate(value) {
  const alphabet = {
    а: "a",
    б: "b",
    в: "v",
    г: "g",
    д: "d",
    е: "e",
    ё: "e",
    ж: "zh",
    з: "z",
    и: "i",
    й: "y",
    к: "k",
    л: "l",
    м: "m",
    н: "n",
    о: "o",
    п: "p",
    р: "r",
    с: "s",
    т: "t",
    у: "u",
    ф: "f",
    х: "h",
    ц: "c",
    ч: "ch",
    ш: "sh",
    щ: "sch",
    ъ: "",
    ы: "y",
    ь: "",
    э: "e",
    ю: "yu",
    я: "ya",
  };

  return value
    .toLowerCase()
    .split("")
    .map((letter) => alphabet[letter] ?? letter)
    .join("")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 80);
}

function getUser(userId) {
  if (!userId) return null;
  if (state.me?.id === userId) return state.me;
  return state.users.find((user) => user.id === userId) || null;
}

function userName(userId, fallback = "Не указан") {
  return getUser(userId)?.full_name || fallback;
}

function renderIdentity() {
  document.querySelector("#identity-name").textContent = state.me.full_name;
  document.querySelector("#identity-role").textContent = roleLabels[state.me.role];
  document.querySelector("#organization-name").textContent = state.organization.name;
  document.querySelector("#new-user-button").hidden = state.me.role !== "admin";
}

function statusBadge(status) {
  return `<span class="badge badge-status-${escapeHtml(status)}">${escapeHtml(
    statusLabels[status],
  )}</span>`;
}

function renderTickets() {
  if (!state.tickets.length) {
    elements.ticketList.innerHTML = `
      <div class="empty-state">
        <div>
          <strong>Заявок пока нет</strong>
          <span>Создайте первую заявку или измените параметры поиска.</span>
        </div>
      </div>
    `;
    return;
  }

  elements.ticketList.innerHTML = state.tickets
    .map(
      (ticket) => `
        <button class="ticket-row" type="button" data-ticket-id="${escapeHtml(ticket.id)}">
          <span class="ticket-main">
            <strong>${escapeHtml(ticket.title)}</strong>
            <span>${escapeHtml(categoryLabels[ticket.category])}${
              ticket.location ? ` · ${escapeHtml(ticket.location)}` : ""
            }</span>
          </span>
          <span>${statusBadge(ticket.status)}</span>
          <span class="priority-label priority-${escapeHtml(ticket.priority)}">
            ${escapeHtml(priorityLabels[ticket.priority])}
          </span>
          <span class="ticket-meta">${escapeHtml(formatDate(ticket.created_at))}</span>
        </button>
      `,
    )
    .join("");
}

async function loadTickets() {
  elements.ticketList.innerHTML = '<div class="loading-state">Загружаем заявки…</div>';
  const params = new URLSearchParams({ limit: "100" });
  const status = elements.statusFilter.value;
  const priority = elements.priorityFilter.value;
  const category = elements.categoryFilter.value;
  const search = elements.ticketSearch.value.trim();
  if (status) params.set("status", status);
  if (priority) params.set("priority", priority);
  if (category) params.set("category", category);
  if (search) params.set("search", search);

  const page = await request(`/tickets?${params}`);
  state.tickets = page.items;
  renderTickets();
}

async function loadMetrics() {
  const statuses = ["new", "in_progress", "resolved"];
  const [all, ...counts] = await Promise.all([
    request("/tickets?limit=1"),
    ...statuses.map((status) => request(`/tickets?status=${status}&limit=1`)),
  ]);
  document.querySelector("#metric-total").textContent = all.total;
  document.querySelector("#metric-new").textContent = counts[0].total;
  document.querySelector("#metric-in-progress").textContent = counts[1].total;
  document.querySelector("#metric-resolved").textContent = counts[2].total;
}

async function loadUsers() {
  if (!["admin", "dispatcher"].includes(state.me.role)) {
    state.users = [];
    return;
  }
  state.users = await request("/users");
}

async function loadDashboard() {
  setAuthenticated(true);
  [state.me, state.organization] = await Promise.all([
    request("/users/me"),
    request("/users/organization"),
  ]);
  renderIdentity();
  await Promise.all([loadUsers(), loadTickets(), loadMetrics()]);
}

function availableStatuses(ticket) {
  if (["admin", "dispatcher"].includes(state.me.role)) {
    return nextManagerStatuses[ticket.status] || [];
  }
  if (state.me.role === "technician") {
    if (ticket.status === "assigned") return ["in_progress"];
    if (ticket.status === "in_progress") return ["resolved"];
  }
  if (state.me.role === "requester" && ticket.status === "resolved") {
    return ["closed"];
  }
  return [];
}

function renderDetails(comments, events) {
  const ticket = state.selectedTicket;
  const assignee = userName(
    ticket.assignee_id,
    ticket.assignee_id ? "Назначенный сотрудник" : "Не назначен",
  );
  const requester = userName(
    ticket.requester_id,
    ticket.requester_id === state.me.id ? "Вы" : "Заявитель",
  );
  const isManager = ["admin", "dispatcher"].includes(state.me.role);
  const actions = availableStatuses(ticket);

  elements.detailBadges.innerHTML = `
    ${statusBadge(ticket.status)}
    <span class="badge">${escapeHtml(categoryLabels[ticket.category])}</span>
    <span class="badge priority-${escapeHtml(ticket.priority)}">
      ${escapeHtml(priorityLabels[ticket.priority])}
    </span>
  `;

  const assignment = isManager
    ? `
      <label class="assignment-box">
        <span>Исполнитель</span>
        <select id="assignee-select">
          <option value="">Не назначен</option>
          ${state.users
            .filter((user) => ["admin", "dispatcher", "technician"].includes(user.role))
            .map(
              (user) => `
                <option value="${escapeHtml(user.id)}" ${
                  user.id === ticket.assignee_id ? "selected" : ""
                }>
                  ${escapeHtml(user.full_name)} · ${escapeHtml(roleLabels[user.role])}
                </option>
              `,
            )
            .join("")}
        </select>
      </label>
    `
    : "";

  const actionButtons = actions
    .map(
      (nextStatus) => `
        <button
          class="button ${nextStatus === "closed" ? "button-secondary" : "button-primary"}"
          type="button"
          data-next-status="${escapeHtml(nextStatus)}"
        >
          ${escapeHtml(statusActionLabel(nextStatus))}
        </button>
      `,
    )
    .join("");

  const commentsMarkup = comments.length
    ? comments
        .map(
          (comment) => `
            <article class="comment">
              <p>${escapeHtml(comment.body)}</p>
              <small>${escapeHtml(userName(comment.author_id, "Участник"))} · ${escapeHtml(
                formatDate(comment.created_at, true),
              )}</small>
            </article>
          `,
        )
        .join("")
    : '<div class="empty-note">Комментариев пока нет.</div>';

  const eventsMarkup = events.length
    ? events
        .slice()
        .reverse()
        .slice(0, 8)
        .map(
          (event) => `
            <article class="event">
              ${escapeHtml(eventLabels[event.event_type] || event.event_type)}
              <small>${escapeHtml(userName(event.actor_id, "Участник"))} · ${escapeHtml(
                formatDate(event.created_at, true),
              )}</small>
            </article>
          `,
        )
        .join("")
    : '<div class="empty-note">История пока пуста.</div>';

  elements.detailContent.innerHTML = `
    <h2 id="detail-title" class="detail-title">${escapeHtml(ticket.title)}</h2>
    <p class="detail-description">${escapeHtml(ticket.description)}</p>
    <div class="detail-meta">
      <div><span>Создал</span><strong>${escapeHtml(requester)}</strong></div>
      <div><span>Исполнитель</span><strong>${escapeHtml(assignee)}</strong></div>
      <div><span>Место</span><strong>${escapeHtml(ticket.location || "Не указано")}</strong></div>
      <div><span>Создана</span><strong>${escapeHtml(formatDate(ticket.created_at, true))}</strong></div>
      <div><span>Версия</span><strong>${escapeHtml(ticket.version)}</strong></div>
    </div>
    ${assignment}
    ${actionButtons ? `<div class="detail-actions">${actionButtons}</div>` : ""}
    <h3 class="section-title">Обсуждение</h3>
    <div class="comment-list">${commentsMarkup}</div>
    <form id="comment-form" class="comment-form">
      <label class="visually-hidden" for="comment-body">Комментарий</label>
      <input id="comment-body" name="body" type="text" maxlength="5000" placeholder="Написать комментарий" required>
      <button class="button button-primary" type="submit">Отправить</button>
    </form>
    <h3 class="section-title">История</h3>
    <div class="event-list">${eventsMarkup}</div>
  `;

  elements.detail.hidden = false;
}

function statusActionLabel(status) {
  return {
    new: "Вернуть в новые",
    assigned: "Вернуть исполнителю",
    in_progress: "Начать работу",
    resolved: "Отметить решённой",
    closed: "Закрыть заявку",
  }[status];
}

async function openTicket(ticketId) {
  try {
    const [ticket, comments, events] = await Promise.all([
      request(`/tickets/${ticketId}`),
      request(`/tickets/${ticketId}/comments`),
      request(`/tickets/${ticketId}/events`),
    ]);
    state.selectedTicket = ticket;
    renderDetails(comments, events);
  } catch (error) {
    showToast(error.message, true);
  }
}

async function refreshSelectedTicket() {
  if (!state.selectedTicket) return;
  await openTicket(state.selectedTicket.id);
}

async function updateSelectedTicket(updates) {
  const ticket = state.selectedTicket;
  if (!ticket) return;
  try {
    state.selectedTicket = await request(`/tickets/${ticket.id}`, {
      method: "PATCH",
      body: { ...updates, expected_version: ticket.version },
    });
    await Promise.all([loadTickets(), loadMetrics()]);
    await refreshSelectedTicket();
    showToast("Заявка обновлена");
  } catch (error) {
    showToast(error.message, true);
    await refreshSelectedTicket();
  }
}

elements.loginTab.addEventListener("click", () => switchAuthTab("login"));
elements.registerTab.addEventListener("click", () => switchAuthTab("register"));

elements.loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  setFormBusy(elements.loginForm, true);
  const form = new FormData(elements.loginForm);
  try {
    const token = await request("/auth/token", {
      method: "POST",
      body: new URLSearchParams({
        username: form.get("email"),
        password: form.get("password"),
      }),
      authenticated: false,
    });
    saveToken(token.access_token);
    await loadDashboard();
  } catch (error) {
    showToast(error.message, true);
  } finally {
    setFormBusy(elements.loginForm, false);
  }
});

let slugEdited = false;
const organizationNameInput = elements.registerForm.elements.organization_name;
const organizationSlugInput = elements.registerForm.elements.organization_slug;
organizationSlugInput.addEventListener("input", () => {
  slugEdited = organizationSlugInput.value.length > 0;
});
organizationNameInput.addEventListener("input", () => {
  if (!slugEdited) organizationSlugInput.value = transliterate(organizationNameInput.value);
});

elements.registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  setFormBusy(elements.registerForm, true);
  const form = Object.fromEntries(new FormData(elements.registerForm));
  try {
    const token = await request("/auth/register", {
      method: "POST",
      body: form,
      authenticated: false,
    });
    saveToken(token.access_token);
    await loadDashboard();
  } catch (error) {
    showToast(error.message, true);
  } finally {
    setFormBusy(elements.registerForm, false);
  }
});

document.querySelector("#logout-button").addEventListener("click", () => logout());
document.querySelector("#password-button").addEventListener("click", () => {
  elements.passwordDialog.showModal();
});
document.querySelector("#new-ticket-button").addEventListener("click", () => {
  elements.ticketDialog.showModal();
});
document.querySelector("#new-user-button").addEventListener("click", () => {
  elements.userDialog.showModal();
});

document.querySelectorAll("[data-close-dialog]").forEach((button) => {
  button.addEventListener("click", () => button.closest("dialog").close());
});

[elements.ticketDialog, elements.userDialog, elements.passwordDialog].forEach((dialog) => {
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
});

elements.ticketForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  setFormBusy(elements.ticketForm, true);
  const body = Object.fromEntries(new FormData(elements.ticketForm));
  try {
    const ticket = await request("/tickets", { method: "POST", body });
    elements.ticketForm.reset();
    elements.ticketDialog.close();
    await Promise.all([loadTickets(), loadMetrics()]);
    await openTicket(ticket.id);
    showToast("Заявка создана");
  } catch (error) {
    showToast(error.message, true);
  } finally {
    setFormBusy(elements.ticketForm, false);
  }
});

elements.userForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  setFormBusy(elements.userForm, true);
  const body = Object.fromEntries(new FormData(elements.userForm));
  try {
    await request("/users", { method: "POST", body });
    elements.userForm.reset();
    elements.userDialog.close();
    await loadUsers();
    showToast("Сотрудник добавлен");
  } catch (error) {
    showToast(error.message, true);
  } finally {
    setFormBusy(elements.userForm, false);
  }
});

elements.passwordForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(elements.passwordForm);
  const newPassword = form.get("new_password");
  if (newPassword !== form.get("confirm_password")) {
    showToast("Новые пароли не совпадают", true);
    return;
  }

  setFormBusy(elements.passwordForm, true);
  try {
    await request("/users/me/password", {
      method: "POST",
      body: {
        current_password: form.get("current_password"),
        new_password: newPassword,
      },
    });
    elements.passwordForm.reset();
    elements.passwordDialog.close();
    logout(false);
    showToast("Пароль изменён. Войдите снова.");
  } catch (error) {
    showToast(error.message, true);
  } finally {
    setFormBusy(elements.passwordForm, false);
  }
});

elements.ticketList.addEventListener("click", (event) => {
  const row = event.target.closest("[data-ticket-id]");
  if (row) openTicket(row.dataset.ticketId);
});

elements.detail.addEventListener("click", async (event) => {
  if (event.target.closest("[data-close-detail]")) {
    elements.detail.hidden = true;
    state.selectedTicket = null;
    return;
  }

  const action = event.target.closest("[data-next-status]");
  if (action) {
    action.disabled = true;
    await updateSelectedTicket({ status: action.dataset.nextStatus });
  }
});

elements.detail.addEventListener("change", async (event) => {
  if (event.target.id === "assignee-select") {
    await updateSelectedTicket({ assignee_id: event.target.value || null });
  }
});

elements.detail.addEventListener("submit", async (event) => {
  if (event.target.id !== "comment-form") return;
  event.preventDefault();
  const form = event.target;
  setFormBusy(form, true);
  try {
    await request(`/tickets/${state.selectedTicket.id}/comments`, {
      method: "POST",
      body: { body: new FormData(form).get("body") },
    });
    form.reset();
    await refreshSelectedTicket();
  } catch (error) {
    showToast(error.message, true);
  } finally {
    setFormBusy(form, false);
  }
});

let searchTimer;
elements.ticketSearch.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => loadTickets().catch((error) => showToast(error.message, true)), 300);
});

[elements.statusFilter, elements.priorityFilter, elements.categoryFilter].forEach((filter) => {
  filter.addEventListener("change", () => {
    loadTickets().catch((error) => showToast(error.message, true));
  });
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !elements.detail.hidden) {
    elements.detail.hidden = true;
    state.selectedTicket = null;
  }
});

if (state.token) {
  loadDashboard().catch((error) => {
    logout(false);
    showToast(error.message, true);
  });
} else {
  setAuthenticated(false);
}
