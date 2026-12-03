import { buildWeeklyIcs } from "/ics.js";

const STORAGE_KEY = "disha.career_gps.v1";
const THEME_KEY = "disha.color_scheme.v1";
const RING_CIRCUMFERENCE = 314.16;

const QUESTIONS = [
  "Building, repairing, or working hands-on with tools and devices",
  "Solving math, logic, or science puzzles",
  "Drawing, visual design, or creative expression",
  "Helping, teaching, or supporting people",
  "Leading teams, pitching ideas, or starting projects",
  "Organising records, numbers, or structured rules",
  "Coding, computers, or technical troubleshooting",
  "Designing products, media, or user experiences",
  "Understanding biology, health, or medicine",
  "Managing money, budgets, or business accounts",
];

const SCALE_LABELS = ["1 Not me", "2 Little", "3 Neutral", "4 Like", "5 Love it"];
const BUDGET_CHOICES = [
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
];
const RELOCATE_CHOICES = [
  { value: "true", label: "Yes" },
  { value: "false", label: "No" },
];

const $ = (id) => document.getElementById(id);

function defaultState() {
  return {
    step: "discover",
    assessment: null,
    recommendations: [],
    selectedRouteId: null,
    roadmap: null,
    milestoneIndex: 0,
    hoursPerWeek: 10,
    loadFactor: 1.0,
    weekNumber: 1,
    startDate: new Date().toISOString().slice(0, 10),
    weekPlan: null,
    completedTasks: [],
    history: [],
    proposal: null,
    lastCheckinMessage: "",
  };
}

let state = loadState();

function loadState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaultState();
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? { ...defaultState(), ...parsed } : defaultState();
  } catch {
    return defaultState();
  }
}

function saveState() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Ignore storage failures cleanly
  }
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function setLiveStatus(message, loading = false) {
  const banner = $("live-status");
  if (!message) {
    banner.hidden = true;
    banner.classList.remove("is-loading");
    banner.textContent = "";
    return;
  }
  banner.textContent = message;
  banner.hidden = false;
  banner.classList.toggle("is-loading", loading);
}

function applyTheme(scheme) {
  const meta = document.querySelector('meta[name="color-scheme"]');
  const btn = $("theme-toggle");
  if (scheme === "light" || scheme === "dark") {
    meta.setAttribute("content", scheme);
    btn.textContent = scheme === "dark" ? "Theme: Dark" : "Theme: Light";
    btn.setAttribute("aria-pressed", "true");
  } else {
    meta.setAttribute("content", "light dark");
    btn.textContent = "Theme: System";
    btn.setAttribute("aria-pressed", "false");
  }
}

function initTheme() {
  let saved = "";
  try {
    saved = localStorage.getItem(THEME_KEY) || "";
  } catch {
    saved = "";
  }
  applyTheme(saved);
  window.addEventListener("storage", (event) => {
    if (event.key === THEME_KEY) applyTheme(event.newValue || "");
  });
  $("theme-toggle").addEventListener("click", () => {
    const current = document.querySelector('meta[name="color-scheme"]').getAttribute("content");
    const next = { "light dark": "dark", dark: "light", light: "light dark" }[current] || "light dark";
    try {
      if (next === "light dark") localStorage.removeItem(THEME_KEY);
      else localStorage.setItem(THEME_KEY, next);
    } catch {
      // Ignore storage errors
    }
    applyTheme(next === "light dark" ? "" : next);
  });
}

function buildRadioCard(name, id, value, labelText, checked) {
  const wrapper = el("div", "radio-card");
  const input = document.createElement("input");
  input.type = "radio";
  input.name = name;
  input.id = id;
  input.value = String(value);
  if (checked) input.checked = true;
  const label = document.createElement("label");
  label.htmlFor = id;
  label.textContent = labelText;
  wrapper.append(input, label);
  return wrapper;
}

function renderQuizForm() {
  const quiz = $("quiz-questions");
  quiz.replaceChildren();
  const saved = state.assessment?.answers || [];

  QUESTIONS.forEach((question, qIdx) => {
    const fieldset = el("fieldset", "quiz-fieldset");
    fieldset.id = `q-group-${qIdx}`;
    const legend = el("legend", "", `${qIdx + 1}. ${question}`);
    const scale = el("div", "quiz-scale");
    SCALE_LABELS.forEach((text, idx) => {
      const score = idx + 1;
      scale.appendChild(buildRadioCard(`q-${qIdx}`, `q-${qIdx}-${score}`, score, text, saved[qIdx] === score));
    });
    fieldset.append(legend, scale);
    quiz.appendChild(fieldset);
  });

  const budgetBox = $("budget-options");
  budgetBox.replaceChildren();
  const curBudget = state.assessment?.budget || "medium";
  BUDGET_CHOICES.forEach((item) =>
    budgetBox.appendChild(buildRadioCard("budget", `budget-${item.value}`, item.value, item.label, curBudget === item.value)),
  );

  const relocBox = $("relocate-options");
  relocBox.replaceChildren();
  const curReloc = state.assessment ? String(state.assessment.willing_to_relocate) : "true";
  RELOCATE_CHOICES.forEach((item) =>
    relocBox.appendChild(
      buildRadioCard("willing_to_relocate", `relocate-${item.value}`, item.value, item.label, curReloc === item.value),
    ),
  );

  if (state.assessment) {
    $("student-name").value = state.assessment.name || "";
    $("years-input").value = String(state.assessment.years_before_earning);
  }
}

async function apiPost(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status}).`;
    try {
      const err = await res.json();
      if (typeof err?.detail === "string") detail = err.detail;
    } catch {
      // Keep default message
    }
    throw new Error(detail);
  }
  return res.json();
}

async function checkHealth() {
  const pill = $("ai-status-pill");
  const text = $("ai-status-text");
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    pill.setAttribute("data-ai", data.ai);
    text.textContent = data.ai === "gemini" ? "AI: Gemini live" : "AI: Offline guide";
  } catch {
    pill.setAttribute("data-ai", "fallback");
    text.textContent = "AI: Offline guide";
  }
}

function updateStepper() {
  const hasRoutes = state.recommendations.length > 0;
  const hasDash = Boolean(state.roadmap && state.weekPlan);
  document.querySelectorAll("[data-step-nav]").forEach((btn) => {
    const target = btn.getAttribute("data-step-nav");
    btn.removeAttribute("aria-current");
    btn.disabled = target === "compare" ? !hasRoutes : target === "route" || target === "week" ? !hasDash : false;
    if (target === state.step) btn.setAttribute("aria-current", "step");
  });
}

function showStep(step, moveFocus = true) {
  state.step = step;
  saveState();
  $("step-discover").hidden = step !== "discover";
  $("step-compare").hidden = step !== "compare";
  $("step-dashboard").hidden = step !== "route" && step !== "week";
  updateStepper();

  if (moveFocus) {
    const headings = { discover: "heading-discover", compare: "heading-compare", route: "heading-route", week: "heading-week" };
    $(headings[step])?.focus();
  }
}

function renderCompareCards() {
  const grid = $("compare-grid");
  grid.replaceChildren();

  state.recommendations.forEach((option) => {
    const card = el("article", "card route-card");
    const top = el("div", "route-card-top");
    const titleWrap = el("div");
    titleWrap.append(
      el("h3", "", option.facts.title),
      el("p", "card-sub", `${option.facts.stream} · ${option.facts.duration_years} yrs · ${option.facts.cost_band} cost`),
    );
    const stamp = el("div", "fit-stamp");
    stamp.append(el("span", "mustard-numeral", `${option.fit}%`), el("span", "fit-stamp-label", "FIT"));
    top.append(titleWrap, stamp);

    const exams = el("div", "chip-list");
    option.facts.exams.forEach((exam) => exams.appendChild(el("span", "chip chip-solid", exam)));

    const jobs = el("div", "chip-list");
    option.facts.first_jobs.forEach((job) => jobs.appendChild(el("span", "chip", job)));

    const riskP = el("p", "risk-box");
    riskP.append(el("strong", "", "Honest risk: "), document.createTextNode(option.risk));

    const chooseBtn = el("button", "btn btn-forest", "Choose this route");
    chooseBtn.type = "button";
    chooseBtn.addEventListener("click", () => selectRoute(option.facts.id));

    card.append(top, exams, jobs, el("p", "", option.why), riskP, chooseBtn);
    grid.appendChild(card);
  });
}

async function selectRoute(routeId) {
  setLiveStatus("Building your roadmap and weekly plan…", true);
  try {
    const roadmap = await apiPost("/api/plan", { route_id: routeId, start_date: state.startDate });
    const weekPlan = await apiPost("/api/week", {
      assessment: state.assessment,
      route_id: routeId,
      milestone_id: roadmap.milestones[0].id,
      hours_per_week: state.hoursPerWeek,
      load_factor: 1.0,
    });
    Object.assign(state, {
      selectedRouteId: routeId,
      roadmap,
      milestoneIndex: 0,
      weekNumber: 1,
      loadFactor: 1.0,
      history: [],
      proposal: null,
      lastCheckinMessage: "",
      weekPlan,
      completedTasks: weekPlan.tasks.map(() => false),
    });
    renderDashboard();
    showStep("route", true);
    setLiveStatus("Roadmap ready. Start with this week's tasks below.");
  } catch (err) {
    setLiveStatus(err.message);
  }
}

function updateProgressDisplay() {
  const total = state.weekPlan?.tasks.length || 0;
  const done = state.completedTasks.filter(Boolean).length;
  const pct = total > 0 ? Math.round((done / total) * 100) : 0;

  $("ring-fill").setAttribute("stroke-dashoffset", (RING_CIRCUMFERENCE - (pct / 100) * RING_CIRCUMFERENCE).toFixed(2));
  $("progress-percent-text").textContent = `${pct}%`;
  const bar = $("progress-bar");
  bar.setAttribute("aria-valuenow", String(pct));
  bar.textContent = `${pct}% complete`;

  const eff = state.weekPlan?.effective_hours ?? state.hoursPerWeek;
  $("week-number-display").textContent = String(state.weekNumber).padStart(2, "0");
  $("week-stats").textContent = `Week ${state.weekNumber} · Load ${state.loadFactor}x · ${eff}h effective`;
  $("checkin-summary").textContent = `${done} of ${total} tasks completed this week`;
}

function renderProposalBanner() {
  const banner = $("proposal-banner");
  banner.replaceChildren();
  if (!state.proposal) {
    banner.hidden = true;
    return;
  }
  const p = state.proposal;
  const top = el("div", "route-card-top");
  top.append(
    el("h3", "", `Route change suggestion: ${p.target_route_title}`),
    (() => {
      const stamp = el("div", "fit-stamp");
      stamp.append(el("span", "mustard-numeral", `${p.target_fit}%`), el("span", "fit-stamp-label", "FIT"));
      return stamp;
    })(),
  );
  const transfer = el("div", "chip-list");
  transfer.appendChild(el("strong", "", "Skills that transfer: "));
  (p.transferable_skills.length ? p.transferable_skills : ["Core study habits"]).forEach((s) =>
    transfer.appendChild(el("span", "chip chip-solid", s)),
  );
  const gained = el("div", "chip-list");
  gained.appendChild(el("strong", "", "New skills: "));
  p.new_skills.forEach((s) => gained.appendChild(el("span", "chip", s)));

  const actions = el("div", "tile-actions");
  const accept = el("button", "btn btn-red btn-sm", "Accept new route");
  accept.type = "button";
  accept.addEventListener("click", () => selectRoute(p.target_route_id));
  const keep = el("button", "btn btn-outline btn-sm", "Keep my route");
  keep.type = "button";
  keep.addEventListener("click", () => {
    state.proposal = null;
    saveState();
    renderProposalBanner();
    setLiveStatus("Kept your current route.");
  });
  actions.append(accept, keep);

  banner.append(top, el("p", "", p.reason), transfer, gained, actions);
  banner.hidden = false;
}

function renderDashboard() {
  if (!state.roadmap || !state.weekPlan) return;
  const routeOpt = state.recommendations.find((r) => r.facts.id === state.selectedRouteId);
  const current = state.roadmap.milestones[state.milestoneIndex] || state.roadmap.milestones[0];

  $("chosen-route-title").textContent = state.roadmap.route_title;
  $("route-meta").textContent = routeOpt
    ? `${routeOpt.facts.stream} · ${state.roadmap.total_weeks} weeks total · Fit ${routeOpt.fit}%`
    : `${state.roadmap.total_weeks} weeks total`;
  $("start-date").value = state.startDate;
  $("hours-per-week").value = String(state.hoursPerWeek);

  const timeline = $("milestone-timeline");
  timeline.replaceChildren();
  state.roadmap.milestones.forEach((m, idx) => {
    const li = el("li", `timeline-item${idx === state.milestoneIndex ? " is-current" : ""}`);
    const stop = el("span", "timeline-stop", String(idx + 1).padStart(2, "0"));
    stop.setAttribute("aria-hidden", "true");
    const top = el("div", "timeline-top");
    top.append(el("span", "timeline-title", m.title), el("span", "chip chip-solid", m.block));
    const btn = el("button", "btn btn-outline btn-sm", idx === state.milestoneIndex ? "You are here" : "Focus this stage");
    btn.type = "button";
    btn.disabled = idx === state.milestoneIndex;
    btn.addEventListener("click", () => switchMilestone(idx));
    li.append(stop, top, el("p", "timeline-dates", `${m.stage} · ${m.start_date} to ${m.end_date}`), btn);
    timeline.appendChild(li);
  });

  const next = state.roadmap.milestones[state.milestoneIndex + 1];
  $("next-milestone-title").textContent = next ? next.title : "First job readiness achieved!";
  $("next-milestone-meta").textContent = next
    ? `${next.block} · Starts ${next.start_date}`
    : "Final milestone reached — keep applying and building projects.";
  $("week-subtitle").textContent = `${current.title} (${current.block})`;

  const tasksBox = $("week-tasks");
  tasksBox.replaceChildren();
  state.weekPlan.tasks.forEach((task, idx) => {
    const row = el("div", "task-row");
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.id = `week-task-${idx}`;
    cb.checked = Boolean(state.completedTasks[idx]);
    cb.addEventListener("change", () => {
      state.completedTasks[idx] = cb.checked;
      saveState();
      updateProgressDisplay();
    });
    const label = document.createElement("label");
    label.className = "task-label";
    label.htmlFor = cb.id;
    const head = el("span", "task-head");
    head.append(el("span", "", task.title), el("span", "chip", `${task.minutes} min`));
    label.append(head, el("span", "task-detail", task.detail));
    row.append(cb, label);
    tasksBox.appendChild(row);
  });

  const feedback = $("checkin-feedback");
  feedback.textContent = state.lastCheckinMessage || "";
  feedback.hidden = !state.lastCheckinMessage;
  renderProposalBanner();
  updateProgressDisplay();
}

async function refreshWeekTasks() {
  if (!state.roadmap || !state.selectedRouteId) return;
  const milestone = state.roadmap.milestones[state.milestoneIndex];
  const weekPlan = await apiPost("/api/week", {
    assessment: state.assessment,
    route_id: state.selectedRouteId,
    milestone_id: milestone.id,
    hours_per_week: state.hoursPerWeek,
    load_factor: state.loadFactor,
  });
  state.weekPlan = weekPlan;
  state.completedTasks = weekPlan.tasks.map(() => false);
  saveState();
  renderDashboard();
}

async function switchMilestone(index) {
  state.milestoneIndex = index;
  setLiveStatus("Updating weekly plan for selected milestone…", true);
  try {
    await refreshWeekTasks();
    setLiveStatus("Updated tasks for the selected milestone.");
  } catch (err) {
    setLiveStatus(err.message);
  }
}

async function runCheckin(completed, total, note) {
  setLiveStatus("Recalculating…", true);
  try {
    const res = await apiPost("/api/checkin", {
      assessment: state.assessment,
      route_id: state.selectedRouteId,
      completed,
      total,
      note,
      history: state.history,
      current_load_factor: state.loadFactor,
    });
    state.history = [...state.history, { completed, total }].slice(-52);
    state.loadFactor = res.new_load_factor;
    state.weekNumber += 1;
    state.proposal = res.proposal;
    state.lastCheckinMessage = res.message;
    await refreshWeekTasks();
    $("checkin-note").value = "";
    setLiveStatus(`Week ${state.weekNumber} ready: ${res.message}`);
  } catch (err) {
    setLiveStatus(err.message);
  }
}

function downloadFile(filename, content, mimeType) {
  const url = URL.createObjectURL(new Blob([content], { type: mimeType }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function wireEvents() {
  $("hero-cta").addEventListener("click", () => showStep("discover", true));
  document.querySelectorAll("[data-step-nav]").forEach((btn) =>
    btn.addEventListener("click", () => showStep(btn.getAttribute("data-step-nav"), true)),
  );

  $("discover-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const errEl = $("discover-error");
    errEl.hidden = true;
    const answers = [];
    for (let i = 0; i < QUESTIONS.length; i += 1) {
      const picked = document.querySelector(`input[name="q-${i}"]:checked`);
      if (!picked) {
        errEl.textContent = `Please answer question ${i + 1} before continuing.`;
        errEl.hidden = false;
        document.querySelector(`#q-group-${i} input`)?.focus();
        return;
      }
      answers.push(Number(picked.value));
    }
    const years = Number($("years-input").value);
    if (!Number.isInteger(years) || years < 2 || years > 7) {
      errEl.textContent = "Max years of study must be between 2 and 7.";
      errEl.hidden = false;
      $("years-input").focus();
      return;
    }
    const assessment = {
      answers,
      budget: document.querySelector('input[name="budget"]:checked')?.value || "medium",
      years_before_earning: years,
      willing_to_relocate: (document.querySelector('input[name="willing_to_relocate"]:checked')?.value || "true") === "true",
      name: $("student-name").value.trim() || null,
    };
    setLiveStatus("Calculating your top 3 Telangana routes…", true);
    try {
      state.recommendations = await apiPost("/api/routes", assessment);
      state.assessment = assessment;
      renderCompareCards();
      showStep("compare", true);
      setLiveStatus("Top 3 routes ready. Choose one to build your roadmap.");
    } catch (err) {
      setLiveStatus("");
      errEl.textContent = err.message;
      errEl.hidden = false;
    }
  });

  $("back-to-discover").addEventListener("click", () => showStep("discover", true));
  $("change-route-btn").addEventListener("click", () => showStep("compare", true));

  $("update-start-date").addEventListener("click", async () => {
    const newDate = $("start-date").value;
    if (!newDate || !state.selectedRouteId) return;
    setLiveStatus("Recalculating timeline dates…", true);
    try {
      state.startDate = newDate;
      state.roadmap = await apiPost("/api/plan", { route_id: state.selectedRouteId, start_date: newDate });
      saveState();
      renderDashboard();
      setLiveStatus("Timeline dates updated.");
    } catch (err) {
      setLiveStatus(err.message);
    }
  });

  $("refresh-week").addEventListener("click", async () => {
    const hours = Number($("hours-per-week").value);
    if (!Number.isInteger(hours) || hours < 1 || hours > 40) {
      setLiveStatus("Hours per week must be a whole number from 1 to 40.");
      $("hours-per-week").focus();
      return;
    }
    state.hoursPerWeek = hours;
    setLiveStatus("Refreshing this week's tasks…", true);
    try {
      await refreshWeekTasks();
      setLiveStatus("Weekly tasks updated.");
    } catch (err) {
      setLiveStatus(err.message);
    }
  });

  $("checkin-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!state.weekPlan) return;
    await runCheckin(state.completedTasks.filter(Boolean).length, state.weekPlan.tasks.length, $("checkin-note").value.trim());
  });

  $("simulate-week").addEventListener("click", async () => {
    if (!state.weekPlan) return;
    const total = state.weekPlan.tasks.length;
    const completed = state.weekNumber % 2 === 1 ? total : Math.max(0, Math.floor(total / 3));
    const note = state.weekNumber % 2 === 1 ? "" : "Tough test week";
    await runCheckin(completed, total, note);
  });

  $("download-ics").addEventListener("click", () => {
    if (!state.roadmap || !state.weekPlan) return;
    const m = state.roadmap.milestones[state.milestoneIndex];
    const ics = buildWeeklyIcs({
      routeTitle: state.roadmap.route_title,
      milestoneTitle: m.title,
      weekNumber: state.weekNumber,
      tasks: state.weekPlan.tasks,
      startDate: state.startDate,
    });
    downloadFile(`disha-week-${state.weekNumber}.ics`, ics, "text/calendar;charset=utf-8");
    setLiveStatus("Downloaded calendar events (.ics).");
  });

  $("export-json").addEventListener("click", () => {
    downloadFile("disha-career-plan.json", JSON.stringify({ exported_at: new Date().toISOString(), ...state }, null, 2), "application/json");
    setLiveStatus("Exported your plan as JSON.");
  });

  $("reset-journey").addEventListener("click", () => {
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      // Ignore storage errors
    }
    state = defaultState();
    renderQuizForm();
    showStep("discover", true);
    setLiveStatus("Journey reset. Start fresh whenever you are ready.");
  });
}

initTheme();
renderQuizForm();
wireEvents();
checkHealth();
if (state.recommendations.length > 0) renderCompareCards();
if (state.roadmap && state.weekPlan) renderDashboard();
showStep(state.step, false);
