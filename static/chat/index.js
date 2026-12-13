import * as api from "./api.js";
import * as conversation from "./conversation.js";
import {createSidebar, sessionName} from "./sidebar.js";
import {resolveTurn, savedTasks, saveTasks} from "./tasks.js";

let sessions = [];
let nextSessionOffset = 0;
let activeSession = null;
let beforeId = null;
let busy = false;
let tasksRestored = false;
let initialized = false;

const sidebar = createSidebar({
  onNew: () => {
    resetConversation();
    conversation.focusInput();
  },
  onMore: () => runAction(loadSessions),
  onOpen: session => runAction(() => openSession(session), "正在加载会话…"),
  onDelete: deleteSession,
  onRename: renameSession,
});

conversation.bindConversation({onSend: sendQuestion, onOlder: () => runAction(loadOlder)});

function renderSessions() {
  sidebar.render(sessions, activeSession, nextSessionOffset !== null);
}

function updateControls() {
  sidebar.setDisabled(busy);
  conversation.setBusy(busy, Boolean(activeSession?.task));
}

// 仅在操作会话或加载历史时锁定侧栏，生成回答只锁定对应会话的输入框。
async function runAction(action, message = "", target) {
  if (busy) return false;
  busy = true;
  conversation.showStatus(message, false, target);
  updateControls();
  try {
    await action();
    conversation.clearStatus(message, target);
    return true;
  } catch (error) {
    conversation.showStatus(error.message || "操作失败，请重试。", true, target);
    return false;
  } finally {
    busy = false;
    updateControls();
  }
}

async function loadSessions() {
  const data = await api.listSessions(nextSessionOffset);
  const existing = new Map(sessions.map(session => [session.session_id, session]));
  const page = [];
  for (const session of data.sessions) {
    const local = existing.get(session.session_id);
    if (local) {
      // 首次加载按服务端顺序排列，复用正在接收 SSE 的会话对象。
      if (nextSessionOffset > 0) continue;
      existing.delete(session.session_id);
      local.title = session.title || local.title;
    }
    page.push(local ?? session);
  }
  sessions = [...existing.values(), ...page];
  nextSessionOffset = data.has_more ? nextSessionOffset + data.sessions.length : null;
  if (activeSession) conversation.setTitle(sessionName(activeSession));
  renderSessions();
}

function setActiveSession(session) {
  activeSession = session;
  sidebar.collapse();
  const id = session?.session_id;
  const url = id ? "#" + id : window.location.pathname + window.location.search;
  window.history.replaceState(null, "", url);
  conversation.setTitle(sessionName(session));
  renderSessions();
  updateControls();
}

function restoreInput(session) {
  const failure = session.failure;
  if (failure && !session.session_id) {
    sessions = sessions.filter(entry => entry !== session);
    resetConversation();
  }
  conversation.setInput(failure?.question ?? "", failure?.message);
}

async function openSession(session) {
  const task = session.task;
  // 首轮可能还没写入会话表，此时只展示正在生成的消息。
  const data = task?.firstTurn || !session.session_id
    ? {turns: [], next_before_id: null}
    : await api.listTurns(session.session_id);
  if (!sessions.includes(session)) sessions.unshift(session);
  const known = id => data.turns.some(turn => turn.task_id === id);
  if (session.failure?.taskId && known(session.failure.taskId)) {
    delete session.failure;
    saveTasks(sessions);
  }
  setActiveSession(session);
  beforeId = data.next_before_id;
  // 加载历史期间任务也可能完成，按任务编号避免重复展示。
  const pending = task && !known(task.taskId) ? task.element : null;
  conversation.showTurns(data.turns, pending, beforeId !== null);
  restoreInput(session);
}

async function loadOlder() {
  const data = await api.listTurns(activeSession.session_id, beforeId);
  beforeId = data.next_before_id;
  conversation.showOlder(data.turns, beforeId !== null);
}

function resetConversation() {
  setActiveSession(null);
  beforeId = null;
  conversation.showTurns([]);
  conversation.setInput("");
}

function renameSession(id, title, status) {
  return runAction(async () => {
    await api.renameSession(id, title);
    const session = sessions.find(entry => entry.session_id === id);
    if (session) session.title = title;
    if (session === activeSession) conversation.setTitle(title);
    renderSessions();
  }, "正在保存…", status);
}

async function deleteSession(session) {
  if (busy || !window.confirm(`删除会话「${sessionName(session)}」及其全部问答记录？此操作无法撤销。`)) return;
  const wasActive = session === activeSession;
  await runAction(async () => {
    await api.deleteSession(session.session_id);
    sessions = sessions.filter(entry => entry !== session);
    saveTasks(sessions);
    if (wasActive) resetConversation();
    else renderSessions();
    if (nextSessionOffset) nextSessionOffset--;
    if (!sessions.length && nextSessionOffset === 0) await loadSessions();
  }, "正在删除会话…");
  if (wasActive && !activeSession) conversation.focusInput();
}

function sendQuestion(question) {
  const session = activeSession ?? {};
  if (!activeSession) sessions.unshift(session);
  const retry = session.failure?.question === question && session.failure.taskId;
  const pending = startTask(session, retry ? session.failure : {question, firstTurn: !session.session_id});
  setActiveSession(session);
  conversation.addPending(pending);
}

function restoreTasks() {
  for (const {session_id, task_id, question, firstTurn} of savedTasks()) {
    // 会话可能尚未写入，或不在历史列表的第一页。
    let session = sessions.find(entry => entry.session_id === session_id);
    if (!session) {
      session = {session_id};
      sessions.unshift(session);
    }
    if (!session.task) startTask(session, {question, taskId: task_id, firstTurn});
  }
}

// 每个会话保留自己的消息元素，切走后仍由原来的 SSE 连接更新。
function startTask(session, {question, firstTurn, taskId}) {
  const pending = conversation.turnElement({question});
  session.task = {question, firstTurn, taskId, element: pending};
  delete session.failure;
  void trackTask(session);
  return pending;
}

async function submitTask(session) {
  const {task} = session;
  const accepted = await api.ask(task.firstTurn ? null : session.session_id, task.question);
  task.taskId = accepted.task_id;
  if (task.firstTurn) {
    session.session_id = accepted.session_id;
    if (session === activeSession) window.history.replaceState(null, "", "#" + session.session_id);
  }
  saveTasks(sessions);
}

async function trackTask(session) {
  const {task} = session;
  const {question, firstTurn, element: pending} = task;
  const reply = conversation.addReplyProgress(pending);
  try {
    if (!task.taskId) await submitTask(session);
    reply.status("等待处理");
    const turn = await resolveTurn(session, reply);
    task.element = conversation.turnElement(turn);
    session.title ||= question.slice(0, 60);
    sessions = [session, ...sessions.filter(entry => entry !== session)];
    if (session === activeSession) {
      pending.replaceWith(task.element);
      conversation.scrollToLatestTurn();
    }
  } catch (error) {
    task.element = null;
    if (error.code === "chat_session_not_found") {
      session.session_id = null;
      task.taskId = null;
    }
    session.failure = {question, firstTurn, taskId: task.taskId, message: error.message};
    if (session === activeSession) {
      conversation.removePending(pending);
      restoreInput(session);
    }
  } finally {
    delete session.task;
    saveTasks(sessions);
    renderSessions();
    updateControls();
  }
}

export async function showChat() {
  conversation.resumeScroll();
  if (initialized || busy) return;
  if (!tasksRestored) {
    restoreTasks();
    tasksRestored = true;
    renderSessions();
  }

  // 列表加载失败仍可打开本地任务，再次进入时只补加载失败的部分。
  const loaded = nextSessionOffset !== 0 || await runAction(loadSessions, "正在加载会话…");
  if (!activeSession) {
    const id = window.location.hash.slice(1);
    const session = id ? sessions.find(entry => entry.session_id === id) ?? {session_id: id} : sessions[0];
    if (session) {
      const opened = await runAction(() => openSession(session), "正在加载会话…");
      if (!opened) return;
    }
  }
  initialized = loaded;
}
