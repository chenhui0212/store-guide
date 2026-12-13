import {bindMenu} from "../shared/menu.js";

const taskTemplate = document.querySelector("#task-template");

const taskStatuses = {
  queued: {label: "排队中", icon: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 7v5l3 2"},
  running: {label: "导入中", icon: ""},
  succeeded: {label: "已完成", icon: "m5 12 4 4L19 6"},
  failed: {label: "导入失败", icon: "m6 6 12 12M18 6 6 18"},
  retrying: {label: "正在重试", icon: "M20 5v5h-5m5 0A8 8 0 1 0 20 15"},
  unavailable: {label: "查询失败", icon: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 8v5m0 3h.01"},
};

export function isKnownStatus(status) {
  return Object.hasOwn(taskStatuses, status);
}

export function createTaskCard(filename, actions) {
  const card = taskTemplate.content.firstElementChild.cloneNode(true);
  const name = card.querySelector(".task-name");
  name.textContent = filename;
  name.title = filename;
  const trigger = card.querySelector(".task-more");
  const menu = card.querySelector(".task-menu");
  trigger.setAttribute("aria-label", `任务操作「${filename}」`);
  bindMenu(trigger, menu, 84);
  menu.querySelector(".task-cancel").addEventListener("click", actions.cancel);
  menu.querySelector(".task-retry").addEventListener("click", actions.retry);
  menu.querySelector(".task-delete").addEventListener("click", actions.remove);

  const timeline = card.querySelector(".task-timeline");
  timeline.setAttribute("aria-label", `${filename}的导入步骤`);
  const view = {card, trigger, timeline, following: true, scrollTop: 0};
  timeline.addEventListener("scroll", () => {
    if (!timeline.clientHeight) return;
    view.scrollTop = timeline.scrollTop;
    view.following = timeline.scrollHeight - timeline.clientHeight - view.scrollTop <= 6;
  }, {passive: true});
  return view;
}

export function showTaskStatus(record, state, message = "") {
  const {card} = record.view;
  if (card.dataset.state !== state) {
    card.dataset.state = state;
    const status = card.querySelector(".task-status");
    const {label, icon} = taskStatuses[state];
    status.title = label;
    status.querySelector("path").setAttribute("d", icon);
    status.querySelector('[role="status"]').textContent = label;
    card.querySelector(".task-actions").hidden = state === "running" || state === "retrying";
    card.querySelector(".task-cancel").hidden = state !== "queued";
    card.querySelector(".task-delete").hidden = state === "queued";
    card.querySelector(".task-retry").hidden = !record.file || (state !== "failed" && state !== "unavailable");
  }
  const detail = card.querySelector(".task-message");
  detail.hidden = !message;
  if (detail.textContent !== message) {
    detail.textContent = message;
    positionTaskTimeline(record.view);
  }
}

export function renderTaskStatus(record) {
  const {task} = record;
  if (task.status === "queued") {
    showTaskStatus(record, task.status, "文件已上传，正在排队等待导入。");
    return;
  }
  const showMessage = task.status === "failed" || task.status === "unavailable";
  showTaskStatus(record, task.status, showMessage ? task.message : "");
}

function createTaskStep(labelText, state, detail) {
  const step = document.createElement("li");
  step.className = "task-step";
  step.dataset.state = state;
  if (state === "running") step.setAttribute("aria-current", "step");

  const label = document.createElement("span");
  label.textContent = labelText;
  const status = document.createElement("span");
  status.className = "task-step-detail";
  status.textContent = detail;
  step.append(label, status);
  return step;
}

export function positionTaskTimeline(view) {
  const {timeline, following, scrollTop} = view;
  if (timeline.clientHeight) timeline.scrollTop = following ? timeline.scrollHeight : scrollTop;
}

export function renderTaskTimeline({view, task}, nodeLabels) {
  const {timeline} = view;
  const completed = task.completed_nodes ?? [];
  const steps = completed.map(({name, duration_seconds}) =>
    createTaskStep(nodeLabels.get(name) ?? name, "done", `${duration_seconds.toFixed(2)} 秒`)
  );
  if (task.stage && task.stage !== completed.at(-1)?.name) {
    const label = nodeLabels.get(task.stage) ?? task.stage;
    if (task.status === "running") steps.push(createTaskStep(label, "running", task.stage_detail || "进行中"));
    if (task.status === "failed") steps.push(createTaskStep(label, "failed", "失败"));
  }
  timeline.querySelector(".task-steps").replaceChildren(...steps);
  timeline.hidden = steps.length === 0;
  positionTaskTimeline(view);
}
