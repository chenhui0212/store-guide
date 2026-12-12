const chatView = document.querySelector("#chat-view");
const sessionsList = document.querySelector("#sessions");
const moreSessions = document.querySelector("#more-sessions");
const newSession = document.querySelector("#new-session");
const toggleHistory = document.querySelector("#toggle-history");
const examples = document.querySelectorAll(".examples button");
const title = document.querySelector("#conversation-title");
const transcript = document.querySelector("#transcript");
const older = document.querySelector("#older");
const emptyChat = document.querySelector("#empty-chat");
const turns = document.querySelector("#turns");
const composer = document.querySelector("#composer");
const questionInput = document.querySelector("#question");
const send = document.querySelector("#send");
const statusMessage = document.querySelector("#status");
const sessionActions = document.querySelector("#session-actions-template");
const renameDialog = document.querySelector("#rename-dialog");
const renameForm = document.querySelector("#rename-form");
const renameInput = document.querySelector("#rename-title");
const renameStatus = document.querySelector("#rename-status");

let sessions = [];
let hasMoreSessions = false;
let sessionId = null;
let beforeId = null;
let retryTask = null;
let busy = false;
let initialized = false;
let scrollOnShow = false;

function scrollToLatestTurn() {
  if (chatView.hidden) {
    scrollOnShow = true;
    return;
  }
  transcript.scrollTop = transcript.scrollHeight;
  scrollOnShow = false;
}

async function request(path, options) {
  const response = await fetch("/api/v1/query" + path, options);
  const data = await response.json();
  if (!response.ok || data.code !== "success") {
    throw new Error(data.message || "请求失败，请重试。");
  }
  return data;
}

function showStatus(message, error = false, target = statusMessage) {
  target.textContent = message;
  target.toggleAttribute("data-error", error);
}

async function runAction(action, message = "", target = statusMessage) {
  if (busy) return;
  busy = true;
  showStatus(message, false, target);
  setDisabled(true);
  try {
    await action();
    showStatus("", false, target);
  } catch (error) {
    showStatus(error.message || "操作失败，请重试。", true, target);
  } finally {
    busy = false;
    setDisabled(false);
  }
}

function setDisabled(disabled) {
  const controls = [newSession, moreSessions, older, questionInput, send, ...examples, ...renameForm.elements];
  for (const control of [...controls, ...sessionsList.querySelectorAll("button")]) {
    control.disabled = disabled;
  }
}

function createSessionActions(session, name) {
  const actions = sessionActions.content.cloneNode(true);
  const trigger = actions.querySelector(".session-more");
  const menu = actions.querySelector(".session-menu");
  trigger.id = "session-actions-" + session.session_id;
  trigger.disabled = busy;
  trigger.setAttribute("aria-label", `会话操作「${name}」`);
  trigger.popoverTargetElement = menu;

  menu.addEventListener("beforetoggle", (event) => {
    if (event.newState !== "open") return;
    const bounds = trigger.getBoundingClientRect();
    const right = Math.max(8, document.documentElement.clientWidth - bounds.right);
    const spaceBelow = window.innerHeight - bounds.bottom;
    menu.style.inset = spaceBelow >= 96
      ? `${bounds.bottom + 5}px ${right}px auto auto`
      : `auto ${right}px ${window.innerHeight - bounds.top + 5}px auto`;
  });
  menu.querySelector(".session-rename").addEventListener("click", () => {
    menu.hidePopover();
    openRenameDialog(session);
  });
  menu.querySelector(".session-delete").addEventListener("click", () => {
    menu.hidePopover();
    deleteSession(session);
  });
  return actions;
}

function renderSessions() {
  sessionsList.replaceChildren();
  for (const session of sessions) {
    const item = document.createElement("li");
    item.className = "session-row";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "session";
    button.disabled = busy;
    button.setAttribute("aria-current", String(session.session_id === sessionId));
    button.addEventListener("click", () => runAction(() => openSession(session.session_id), "正在加载会话…"));

    const name = document.createElement("span");
    name.className = "session-name";
    name.textContent = session.title || "新会话";
    button.title = name.textContent;
    button.append(name);

    item.append(button, createSessionActions(session, name.textContent));
    sessionsList.append(item);
  }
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
    const candidateLists = answer.querySelectorAll(":scope > p + ol");
    if ([...candidateLists].some((list) => list.previousElementSibling.textContent.endsWith("」的候选商品"))) {
      answer.classList.add("item-clarification");
    }
    element.append(answer);
  }
  return element;
}

function sessionPath(id) {
  return "/sessions/" + encodeURIComponent(id);
}

function turnsPath(id) {
  return sessionPath(id) + "/turns";
}

function addReplyProgress(turn) {
  const bubble = document.createElement("div");
  bubble.className = "bubble answer";
  const preview = document.createElement("div");
  preview.className = "reply-preview";
  preview.hidden = true;
  const indicator = document.createElement("div");
  indicator.className = "reply-progress";
  const label = document.createElement("span");
  label.textContent = "正在提交问题";
  const dots = document.createElement("span");
  dots.className = "reply-dots";
  dots.setAttribute("aria-hidden", "true");
  dots.append(document.createElement("span"), document.createElement("span"), document.createElement("span"));
  indicator.append(label, dots);
  bubble.append(preview, indicator);
  turn.append(bubble);
  return {label, preview, indicator};
}

function answerPreviewText(answer) {
  const text = answer.replace(/\[\[IMAGE_\d+]]/g, "");
  const start = text.lastIndexOf("[[");
  if (start >= 0) {
    const suffix = text.slice(start);
    if ("[[IMAGE_".startsWith(suffix) || /^\[\[IMAGE_\d*]?$/.test(suffix)) {
      return text.slice(0, start);
    }
  }
  return text.endsWith("[") ? text.slice(0, -1) : text;
}

function waitForTask(taskId, {label, preview, indicator}) {
  return new Promise((resolve, reject) => {
    const url = "/api/v1/query/tasks/" + encodeURIComponent(taskId);
    const source = new EventSource(url);
    let answer = "";
    let reconnectTimer;

    function finish(callback, value) {
      clearTimeout(reconnectTimer);
      source.close();
      callback(value);
    }

    source.onopen = () => {
      clearTimeout(reconnectTimer);
      reconnectTimer = undefined;
      indicator.hidden = !preview.hidden;
    };
    source.onerror = () => {
      const error = new Error("进度连接已断开，请重试。");
      if (source.readyState === EventSource.CLOSED) {
        finish(reject, error);
        return;
      }
      label.textContent = "正在重新连接进度";
      indicator.hidden = false;
      reconnectTimer ??= setTimeout(() => finish(reject, error), 30000);
    };
    source.addEventListener("status", (event) => {
      try {
        const progress = JSON.parse(event.data);
        if (progress.status === "succeeded" || progress.status === "failed") {
          finish(resolve, progress);
        } else {
          label.textContent = progress.message;
        }
      } catch {
        finish(reject, new Error("无法读取查询进度，请重试。"));
      }
    });
    source.addEventListener("answer_preview", (event) => {
      try {
        const {text, append} = JSON.parse(event.data);
        answer = append ? answer + text : text;
        const visibleText = answerPreviewText(answer);
        if (!visibleText.trim()) return;
        preview.textContent = visibleText;
        preview.hidden = false;
        indicator.hidden = true;
        scrollToLatestTurn();
      } catch {
        finish(reject, new Error("无法读取回答预览，请重试。"));
      }
    });
  });
}

function setActiveSession(id) {
  sessionId = id;
  toggleHistory.setAttribute("aria-expanded", "false");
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
  scrollToLatestTurn();
}

function resetConversation() {
  setActiveSession(null);
  turns.replaceChildren();
  beforeId = null;
  older.hidden = true;
  emptyChat.hidden = false;
  retryTask = null;
  questionInput.value = "";
}

function openRenameDialog(session) {
  renameForm.dataset.sessionId = session.session_id;
  renameInput.value = session.title || "";
  showStatus("", false, renameStatus);
  renameDialog.showModal();
  renameInput.select();
}

renameForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const newTitle = renameInput.value.trim();
  if (!newTitle) {
    renameInput.value = "";
    renameInput.reportValidity();
    return;
  }

  const id = renameForm.dataset.sessionId;
  await runAction(async () => {
    await request(sessionPath(id), {
      method: "PATCH",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({title: newTitle}),
    });
    const session = sessions.find((entry) => entry.session_id === id);
    if (session) session.title = newTitle;
    if (id === sessionId) title.textContent = newTitle;
    renameDialog.close();
    renderSessions();
  }, "正在保存…", renameStatus);
  if (renameDialog.open) renameInput.focus();
  else document.getElementById("session-actions-" + id)?.focus();
});

document.querySelector("#cancel-rename").addEventListener("click", () => renameDialog.close());
renameDialog.addEventListener("cancel", (event) => {
  if (busy) event.preventDefault();
});

function closeSessionMenu() {
  sessionsList.querySelector(".session-menu:popover-open")?.hidePopover();
}

sessionsList.addEventListener("scroll", closeSessionMenu);
window.addEventListener("scroll", closeSessionMenu);
window.addEventListener("resize", closeSessionMenu);

async function deleteSession(session) {
  const name = session.title || "新会话";
  if (busy || !window.confirm(`删除会话「${name}」及其全部问答记录？此操作无法撤销。`)) return;

  const id = session.session_id;
  const wasActive = id === sessionId;
  await runAction(async () => {
    await request(sessionPath(id), {method: "DELETE"});
    sessions = sessions.filter((entry) => entry.session_id !== id);
    if (wasActive) resetConversation();
    else renderSessions();
    await loadSessions();
  }, "正在删除会话…");
  if (wasActive && sessionId === null) questionInput.focus();
}

toggleHistory.addEventListener("click", () => {
  toggleHistory.setAttribute("aria-expanded", String(toggleHistory.getAttribute("aria-expanded") !== "true"));
});

for (const example of examples) {
  example.addEventListener("click", () => {
    questionInput.value = example.textContent.trim();
    questionInput.focus();
  });
}

newSession.addEventListener("click", () => {
  resetConversation();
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

questionInput.addEventListener("keydown", (event) => {
  // 某些浏览器在输入法确认候选字时仅用 229 标记组合输入。
  if (event.key !== "Enter" || event.shiftKey || event.isComposing || event.keyCode === 229) return;
  event.preventDefault();
  if (!event.repeat && !send.disabled) composer.requestSubmit(send);
});

composer.addEventListener("submit", (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();
  if (!question) return;
  runAction(async () => {
    const pending = turnElement({question});
    const reply = addReplyProgress(pending);
    turns.append(pending);
    emptyChat.hidden = true;
    questionInput.value = "";
    scrollToLatestTurn();

    let turn;
    try {
      if (retryTask?.question !== question) {
        retryTask = null;
        const {task_id} = await request(sessionId ? turnsPath(sessionId) : "/turns", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({question}),
        });
        retryTask = {question, task_id};
      }

      reply.label.textContent = "等待处理";
      const result = await waitForTask(retryTask.task_id, reply);
      retryTask = null;
      if (result.status === "failed") throw new Error(result.message);
      turn = result.turn;
    } catch (error) {
      pending.remove();
      emptyChat.hidden = turns.childElementCount > 0;
      questionInput.value = question;
      throw error;
    }

    if (!sessionId) setActiveSession(turn.session_id);
    pending.replaceWith(turnElement(turn));
    scrollToLatestTurn();
    await loadSessions();
    title.textContent = sessions.find((session) => session.session_id === sessionId)?.title || "新会话";
  });
});

export function showChat() {
  if (scrollOnShow) scrollToLatestTurn();
  if (initialized) return;

  initialized = true;
  void runAction(async () => {
    await loadSessions();
    const requestedSession = window.location.hash.slice(1);
    const id = requestedSession || sessions[0]?.session_id;
    if (id) await openSession(id);
  }, "正在加载会话…");
}
