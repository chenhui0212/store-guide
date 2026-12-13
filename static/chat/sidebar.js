import {bindMenu, closeMenu} from "../shared/menu.js";

const list = document.querySelector("#sessions");
const moreSessions = document.querySelector("#more-sessions");
const newSession = document.querySelector("#new-session");
const toggleHistory = document.querySelector("#toggle-history");
const actionsTemplate = document.querySelector("#session-actions-template");
const dialog = document.querySelector("#rename-dialog");
const form = document.querySelector("#rename-form");
const title = document.querySelector("#rename-title");
const status = document.querySelector("#rename-status");

export function sessionName(session) {
  const question = session?.task?.question ?? session?.failure?.question;
  return session?.title || question?.slice(0, 60) || "新会话";
}

function sessionActions(session, name, onDelete) {
  const actions = actionsTemplate.content.cloneNode(true);
  const trigger = actions.querySelector(".session-more");
  const menu = actions.querySelector(".session-menu");
  trigger.id = "session-actions-" + session.session_id;
  trigger.setAttribute("aria-label", `会话操作「${name}」`);
  bindMenu(trigger, menu, 96);

  menu.querySelector(".session-rename").addEventListener("click", () => {
    menu.hidePopover();
    form.dataset.sessionId = session.session_id;
    title.value = session.title || "";
    status.textContent = "";
    status.removeAttribute("data-error");
    dialog.showModal();
    title.select();
  });
  menu.querySelector(".session-delete").addEventListener("click", () => {
    menu.hidePopover();
    onDelete(session);
  });
  return actions;
}

export function createSidebar({onNew, onMore, onOpen, onDelete, onRename}) {
  newSession.addEventListener("click", onNew);
  moreSessions.addEventListener("click", onMore);
  list.addEventListener("scroll", () => closeMenu(list));
  toggleHistory.addEventListener("click", () => {
    toggleHistory.setAttribute("aria-expanded", String(toggleHistory.getAttribute("aria-expanded") !== "true"));
  });

  document.querySelector("#cancel-rename").addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", event => {
    if (title.disabled) event.preventDefault();
  });
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const newTitle = title.value.trim();
    if (!newTitle) {
      title.value = "";
      title.reportValidity();
      return;
    }
    const id = form.dataset.sessionId;
    if (await onRename(id, newTitle, status)) {
      dialog.close();
      document.getElementById("session-actions-" + id)?.focus();
    } else {
      title.focus();
    }
  });

  function render(sessions, activeSession, hasMore) {
    list.replaceChildren();
    for (const session of sessions) {
      const row = document.createElement("li");
      row.className = "session-row";
      const button = document.createElement("button");
      button.type = "button";
      button.className = "session";
      button.setAttribute("aria-current", String(session === activeSession));
      button.addEventListener("click", () => onOpen(session));

      const name = document.createElement("span");
      name.className = "session-name";
      name.textContent = sessionName(session);
      button.title = name.textContent;
      button.append(name);
      row.append(button);
      if (session.task) {
        button.setAttribute("aria-busy", "true");
        button.title += " · 正在回答";
      } else if (session.session_id) {
        row.append(sessionActions(session, name.textContent, onDelete));
      }
      list.append(row);
    }
    moreSessions.hidden = !hasMore;
    if (newSession.disabled) setDisabled(true);
  }

  function setDisabled(disabled) {
    for (const control of [newSession, moreSessions, ...form.elements, ...list.querySelectorAll("button")]) {
      control.disabled = disabled;
    }
  }

  function collapse() {
    toggleHistory.setAttribute("aria-expanded", "false");
  }

  return {render, setDisabled, collapse};
}
