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
const taskStorageKey = "store-guide.query.tasks";

let sessions = [];
let nextSessionOffset = 0;
let activeSession = null;
let beforeId = null;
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
    const error = new Error(data.message || "请求失败，请重试。");
    error.code = data.code;
    throw error;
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
    if (target.textContent === message) showStatus("", false, target);
  } catch (error) {
    showStatus(error.message || "操作失败，请重试。", true, target);
  } finally {
    busy = false;
    setDisabled(false);
  }
}

function setDisabled(disabled) {
  const controls = [newSession, moreSessions, older, ...renameForm.elements];
  for (const control of [...controls, ...sessionsList.querySelectorAll("button")]) {
    control.disabled = disabled;
  }
  updateComposer();
}

function updateComposer() {
  const disabled = busy || Boolean(activeSession?.task);
  for (const control of [questionInput, send, ...examples]) control.disabled = disabled;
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

function sessionName(session) {
  const question = session?.task?.question ?? session?.failure?.question;
  return session?.title || question?.slice(0, 60) || "新会话";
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
    button.setAttribute("aria-current", String(session === activeSession));
    button.addEventListener("click", () => runAction(() => openSession(session), "正在加载会话…"));

    const name = document.createElement("span");
    name.className = "session-name";
    name.textContent = sessionName(session);
    button.title = name.textContent;
    button.append(name);

    item.append(button);
    if (session.task) {
      button.setAttribute("aria-busy", "true");
      button.title += " · 正在回答";
    } else if (session.session_id) {
      item.append(createSessionActions(session, name.textContent));
    }
    sessionsList.append(item);
  }
  moreSessions.hidden = nextSessionOffset === null;
}

async function loadSessions() {
  // 只按服务端返回的条数翻页，避免尚未创建的会话挤掉历史记录。
  const data = await request("/sessions?offset=" + nextSessionOffset);
  nextSessionOffset = data.has_more ? nextSessionOffset + data.sessions.length : null;
  const existing = new Set(sessions.map(session => session.session_id));
  sessions.push(...data.sessions.filter(session => !existing.has(session.session_id)));
  renderSessions();
}

function saveTasks() {
  const records = [];
  for (const session of sessions) {
    // 连接中断后仍可用原任务编号重连。
    const task = session.task ?? session.failure;
    if (!task?.taskId) continue;
    records.push({
      session_id: session.session_id,
      task_id: task.taskId,
      question: task.question,
      firstTurn: task.firstTurn,
    });
  }
  try {
    if (records.length) sessionStorage.setItem(taskStorageKey, JSON.stringify(records));
    else sessionStorage.removeItem(taskStorageKey);
  } catch {
    // 浏览器限制存储时，当前页面仍可正常接收回复。
  }
}

function restoreTasks() {
  let records;
  try {
    records = JSON.parse(sessionStorage.getItem(taskStorageKey) ?? "[]");
  } catch {
    return;
  }
  if (!Array.isArray(records) || !records.length) return;

  for (const record of records) {
    const {session_id, task_id, question, firstTurn} = record ?? {};
    if (typeof session_id !== "string" || !session_id || typeof task_id !== "string" || !task_id
        || typeof question !== "string" || typeof firstTurn !== "boolean") continue;
    // 会话可能尚未写入，或不在历史列表的第一页。
    let session = sessions.find(entry => entry.session_id === session_id);
    if (!session) {
      session = {session_id};
      sessions.unshift(session);
    }
    if (!session.task) startTask(session, {question, taskId: task_id, firstTurn});
  }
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
        if (preview.isConnected) scrollToLatestTurn();
      } catch {
        finish(reject, new Error("无法读取回答预览，请重试。"));
      }
    });
  });
}

function setActiveSession(session) {
  activeSession = session;
  toggleHistory.setAttribute("aria-expanded", "false");
  const id = session?.session_id;
  const url = id ? "#" + id : window.location.pathname + window.location.search;
  window.history.replaceState(null, "", url);
  title.textContent = sessionName(session);
  renderSessions();
  updateComposer();
}

function restoreInput(session) {
  const failure = session.failure;
  if (failure && !session.session_id) {
    // 首次提交失败，恢复为可重新发送的新会话。
    sessions = sessions.filter(entry => entry !== session);
    resetConversation();
  }
  questionInput.value = failure?.question ?? "";
  showStatus(failure?.message ?? "", Boolean(failure));
}

async function openSession(session) {
  const task = session.task;
  // 首轮可能还没写入会话表，此时页面上只有正在生成的这一轮。
  const data = task?.firstTurn || !session.session_id
    ? {turns: [], next_before_id: null}
    : await request(turnsPath(session.session_id));
  if (!sessions.includes(session)) sessions.unshift(session);
  if (session.failure?.taskId && data.turns.some(turn => turn.task_id === session.failure.taskId)) {
    delete session.failure;
    saveTasks();
  }
  setActiveSession(session);
  turns.replaceChildren(...data.turns.map(turnElement));
  // 加载历史期间任务也可能完成，按任务编号避免重复展示。
  if (task?.element && !data.turns.some(turn => turn.task_id === task.taskId)) {
    turns.append(task.element);
  }
  beforeId = data.next_before_id;
  older.hidden = beforeId === null;
  emptyChat.hidden = turns.childElementCount > 0;
  restoreInput(session);
  scrollToLatestTurn();
}

function resetConversation() {
  setActiveSession(null);
  turns.replaceChildren();
  beforeId = null;
  older.hidden = true;
  emptyChat.hidden = false;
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
    if (session === activeSession) title.textContent = newTitle;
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
  const name = sessionName(session);
  if (busy || !window.confirm(`删除会话「${name}」及其全部问答记录？此操作无法撤销。`)) return;

  const id = session.session_id;
  const wasActive = session === activeSession;
  await runAction(async () => {
    await request(sessionPath(id), {method: "DELETE"});
    sessions = sessions.filter((entry) => entry.session_id !== id);
    saveTasks();
    if (wasActive) resetConversation();
    else renderSessions();
    if (nextSessionOffset) nextSessionOffset--;
    if (!sessions.length && nextSessionOffset === 0) await loadSessions();
  }, "正在删除会话…");
  if (wasActive && !activeSession) questionInput.focus();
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

moreSessions.addEventListener("click", () => runAction(loadSessions));

older.addEventListener("click", () => runAction(async () => {
  const data = await request(turnsPath(activeSession.session_id) + "?before_id=" + beforeId);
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
  if (!question || busy || activeSession?.task) return;

  const session = activeSession ?? {};
  if (!activeSession) sessions.unshift(session);
  const retry = session.failure?.question === question && session.failure.taskId;
  const pending = startTask(session, retry ? session.failure : {question, firstTurn: !session.session_id});
  setActiveSession(session);
  showStatus("");
  turns.append(pending);
  emptyChat.hidden = true;
  questionInput.value = "";
  scrollToLatestTurn();
});

// 每个会话保留自己的消息元素，切走后仍由原来的 SSE 连接更新。
function startTask(session, {question, firstTurn, taskId}) {
  const pending = turnElement({question});
  session.task = {question, firstTurn, taskId, element: pending};
  delete session.failure;
  void trackTask(session);
  return pending;
}

async function trackTask(session) {
  const task = session.task;
  const {question, firstTurn, element: pending} = task;
  const reply = addReplyProgress(pending);
  let result;
  try {
    if (!task.taskId) {
      const accepted = await request(task.firstTurn ? "/turns" : turnsPath(session.session_id), {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({question}),
      });
      task.taskId = accepted.task_id;
      if (task.firstTurn) {
        session.session_id = accepted.session_id;
        if (session === activeSession) window.history.replaceState(null, "", "#" + session.session_id);
      }
      saveTasks();
    }

    reply.label.textContent = "等待处理";
    result = await waitForTask(task.taskId, reply);
    let turn = result.turn;
    if (result.code === "query_task_not_found") {
      // 任务已过期或服务已重启，回答可能已经保存到历史记录。
      const history = await request(turnsPath(session.session_id));
      turn = history.turns.find(entry => entry.task_id === task.taskId);
    }
    if (!turn) throw new Error(result.message);
    task.element = turnElement(turn);
    session.title ||= question.slice(0, 60);
    sessions = [session, ...sessions.filter(entry => entry !== session)];
    if (session === activeSession) {
      pending.replaceWith(task.element);
      scrollToLatestTurn();
    }
  } catch (error) {
    task.element = null;
    if (error.code === "chat_session_not_found") session.session_id = null;
    session.failure = {question, firstTurn, taskId: result ? null : task.taskId, message: error.message};
    if (session === activeSession) {
      pending.remove();
      emptyChat.hidden = turns.childElementCount > 0;
      restoreInput(session);
    }
  } finally {
    delete session.task;
    saveTasks();
    renderSessions();
    updateComposer();
  }
}

export function showChat() {
  if (scrollOnShow) scrollToLatestTurn();
  if (initialized) return;

  initialized = true;
  void runAction(async () => {
    await loadSessions();
    restoreTasks();
    const id = window.location.hash.slice(1);
    const session = id ? sessions.find(entry => entry.session_id === id) ?? {session_id: id} : sessions[0];
    if (session) await openSession(session);
  }, "正在加载会话…");
}
