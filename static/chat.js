const sessionsList = document.querySelector("#sessions");
const emptySessions = document.querySelector("#empty-sessions");
const moreSessions = document.querySelector("#more-sessions");
const newSession = document.querySelector("#new-session");
const title = document.querySelector("#conversation-title");
const transcript = document.querySelector("#transcript");
const older = document.querySelector("#older");
const emptyChat = document.querySelector("#empty-chat");
const turns = document.querySelector("#turns");
const composer = document.querySelector("#composer");
const questionInput = document.querySelector("#question");
const send = document.querySelector("#send");
const statusMessage = document.querySelector("#status");
const dateFormat = new Intl.DateTimeFormat("zh-CN", {dateStyle: "medium", timeStyle: "short"});

let sessions = [];
let hasMoreSessions = false;
let sessionId = null;
let beforeId = null;
let retryTask = null;
let busy = false;

async function request(path, options) {
  const response = await fetch("/api/v1/query" + path, options);
  const data = await response.json();
  if (!response.ok || data.code !== "success") {
    throw new Error(data.message || "请求失败，请重试。");
  }
  return data;
}

function showStatus(message, error = false) {
  statusMessage.textContent = message;
  statusMessage.toggleAttribute("data-error", error);
}

async function runAction(action, message = "") {
  if (busy) return;
  busy = true;
  showStatus(message);
  setDisabled(true);
  try {
    await action();
    showStatus("");
  } catch (error) {
    showStatus(error.message || "操作失败，请重试。", true);
  } finally {
    busy = false;
    setDisabled(false);
  }
}

function setDisabled(disabled) {
  for (const control of [newSession, moreSessions, older, questionInput, send, ...sessionsList.querySelectorAll("button")]) {
    control.disabled = disabled;
  }
}

function renderSessions() {
  sessionsList.replaceChildren();
  for (const session of sessions) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "session";
    button.disabled = busy;
    button.setAttribute("aria-current", String(session.session_id === sessionId));
    button.addEventListener("click", () => runAction(() => openSession(session.session_id), "正在加载会话…"));

    const name = document.createElement("span");
    name.className = "session-name";
    name.textContent = session.title || "新会话";
    const date = document.createElement("time");
    date.dateTime = session.updated_at;
    date.textContent = dateFormat.format(new Date(session.updated_at));
    button.append(name, date);
    item.append(button);
    sessionsList.append(item);
  }
  emptySessions.hidden = sessions.length > 0;
  moreSessions.hidden = !hasMoreSessions;
}

async function loadSessions(offset = 0) {
  const data = await request("/sessions?offset=" + offset);
  sessions = offset ? [...sessions, ...data.sessions] : data.sessions;
  hasMoreSessions = data.has_more;
  renderSessions();
}

function turnElement(turn) {
  const element = document.createElement("div");
  element.className = "turn";
  const question = document.createElement("div");
  question.className = "bubble question";
  question.textContent = turn.question;
  element.append(question);
  if (turn.answer_html !== undefined) {
    const answer = document.createElement("div");
    answer.className = "bubble answer";
    answer.innerHTML = turn.answer_html;
    element.append(answer);
  }
  return element;
}

function turnsPath(id) {
  return "/sessions/" + encodeURIComponent(id) + "/turns";
}

function setActiveSession(id) {
  sessionId = id;
  const url = id ? "#" + id : window.location.pathname + window.location.search;
  window.history.replaceState(null, "", url);
  title.textContent = sessions.find((session) => session.session_id === id)?.title || "新会话";
  renderSessions();
}

async function openSession(id) {
  const data = await request(turnsPath(id));
  setActiveSession(id);
  turns.replaceChildren(...data.turns.map(turnElement));
  beforeId = data.next_before_id;
  older.hidden = beforeId === null;
  emptyChat.hidden = data.turns.length > 0;
  questionInput.value = "";
  retryTask = null;
  transcript.scrollTop = transcript.scrollHeight;
}

function newTaskId() {
  if (crypto.randomUUID) return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
}

newSession.addEventListener("click", () => {
  setActiveSession(null);
  turns.replaceChildren();
  beforeId = null;
  older.hidden = true;
  emptyChat.hidden = false;
  retryTask = null;
  questionInput.value = "";
  showStatus("");
  questionInput.focus();
});

moreSessions.addEventListener("click", () => runAction(() => loadSessions(sessions.length)));

older.addEventListener("click", () => runAction(async () => {
  const data = await request(turnsPath(sessionId) + "?before_id=" + beforeId);
  const previousHeight = transcript.scrollHeight;
  turns.prepend(...data.turns.map(turnElement));
  beforeId = data.next_before_id;
  older.hidden = beforeId === null;
  transcript.scrollTop += transcript.scrollHeight - previousHeight;
}));

composer.addEventListener("submit", (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();
  if (!question) return;
  runAction(async () => {
    if (retryTask?.question !== question) retryTask = {question, task_id: newTaskId()};
    const pending = turnElement({question});
    turns.append(pending);
    emptyChat.hidden = true;
    questionInput.value = "";
    transcript.scrollTop = transcript.scrollHeight;

    const data = await request(sessionId ? turnsPath(sessionId) : "/turns", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(retryTask),
    }).catch((error) => {
      pending.remove();
      emptyChat.hidden = turns.childElementCount > 0;
      questionInput.value = question;
      throw error;
    });

    if (!sessionId) setActiveSession(data.turn.session_id);
    pending.replaceWith(turnElement(data.turn));
    retryTask = null;
    transcript.scrollTop = transcript.scrollHeight;
    await loadSessions();
    title.textContent = sessions.find((session) => session.session_id === sessionId)?.title || "新会话";
  }, "正在生成回复…");
});

runAction(async () => {
  await loadSessions();
  const requestedSession = window.location.hash.slice(1);
  const id = requestedSession || sessions[0]?.session_id;
  if (id) await openSession(id);
}, "正在加载会话…");
