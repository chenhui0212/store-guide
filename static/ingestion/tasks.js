import {closeMenu} from "../shared/menu.js";
import {readRecords, saveRecords} from "../shared/storage.js";
import * as api from "./api.js";
import {
  createTaskCard, positionTaskTimeline, renderTaskStatus, renderTaskTimeline, showTaskStatus,
} from "./task-card.js";

const tasksEmpty = document.querySelector("#tasks-empty");
const taskCount = document.querySelector("#task-count");
const taskList = document.querySelector("#task-list");
const clearCompletedButton = document.querySelector("#clear-completed-tasks");
const taskStorageKey = "store-guide.ingestion.tasks";
const taskStatuses = ["queued", "running", "succeeded", "failed"];
const savedStatuses = [...taskStatuses, "unavailable"];
const records = new Set();
let nodeLabels = new Map();

function isActive(task) {
  return task.status === "queued" || task.status === "running";
}

function isValidTask(task, statuses = taskStatuses) {
  if (typeof task?.task_id !== "string" || !statuses.includes(task.status)) return false;
  const nodes = task.completed_nodes ?? [];
  return Array.isArray(nodes) && nodes.every(node =>
    typeof node?.name === "string" && Number.isFinite(node.duration_seconds)
  );
}

function priority(task) {
  if (task.status === "queued") return 1;
  return task.status === "succeeded" ? 2 : 0;
}

export function setNodeLabels(labels) {
  nodeLabels = labels;
  for (const record of records) renderTaskTimeline(record, labels);
}

export function positionTimelines() {
  for (const {view} of records) positionTaskTimeline(view);
}

function renderTaskList() {
  closeMenu(taskList);
  const ordered = [...records].reverse().sort((a, b) => priority(a.task) - priority(b.task));
  taskCount.textContent = ordered.length;
  tasksEmpty.hidden = ordered.length > 0;
  clearCompletedButton.disabled = !ordered.some(({task}) => task.status === "succeeded");

  for (const [index, {view}] of ordered.entries()) {
    const current = taskList.children[index];
    if (current !== view.card) taskList.insertBefore(view.card, current ?? null);
    positionTaskTimeline(view);
  }
}

function saveTasks() {
  // File 仅在本页保留供重试，刷新后只恢复任务信息。
  saveRecords(taskStorageKey, Array.from(records, ({filename, task}) => ({filename, task})).reverse());
}

function removeTask(record) {
  records.delete(record);
  record.view.card.remove();
}

function clearTask(record) {
  removeTask(record);
  renderTaskList();
  saveTasks();
}

clearCompletedButton.addEventListener("click", () => {
  for (const record of records) {
    if (record.task.status === "succeeded") removeTask(record);
  }
  renderTaskList();
  saveTasks();
});

async function cancelTask(record) {
  if (record.task.status !== "queued" || record.cancelPending) return;
  const {trigger, card} = record.view;
  closeMenu(taskList);
  record.cancelPending = true;
  trigger.disabled = true;
  try {
    await api.cancelTask(record.task.task_id);
    if (records.has(record)) clearTask(record);
  } catch (error) {
    if (records.has(record)) showTaskStatus(record, card.dataset.state, error.message || "取消任务失败，请重试。");
  } finally {
    record.cancelPending = false;
    trigger.disabled = false;
  }
}

async function retryTask(record) {
  const {trigger} = record.view;
  if (!record.file || trigger.disabled) return;
  closeMenu(taskList);
  trigger.disabled = true;
  try {
    const error = await uploadFile(record.file);
    showTaskStatus(record, record.task.status, error || record.task.message);
  } finally {
    trigger.disabled = false;
  }
}

function addTask(filename, task, file = null) {
  const record = {filename, task, file};
  record.view = createTaskCard(filename, {
    cancel: () => cancelTask(record),
    retry: () => retryTask(record),
    remove: () => clearTask(record),
  });
  records.add(record);
  renderTaskStatus(record);
  renderTaskTimeline(record, nodeLabels);
  if (isActive(task)) {
    trackTask(record).catch(error => console.error("导入任务进度更新失败", task.task_id, error));
  }
}

function updateTask(record, task) {
  const previous = record.task;
  record.task = task;
  if (task.status === "succeeded") record.file = null;
  // 即使进度没有变化，也要清除上一次轮询的临时错误。
  renderTaskStatus(record);
  if (JSON.stringify(previous) === JSON.stringify(task)) return;
  saveTasks();
  renderTaskTimeline(record, nodeLabels);
  if (priority(previous) !== priority(task)) renderTaskList();
}

function markUnavailable(record, message) {
  updateTask(record, {...record.task, status: "unavailable", stage: null, message});
}

function canRetry(error) {
  return error instanceof TypeError || error.name === "TimeoutError"
    || error.status === 408 || error.status === 429 || error.status >= 500;
}

async function trackTask(record) {
  const id = record.task.task_id;
  while (records.has(record) && isActive(record.task)) {
    let task;
    try {
      task = await api.getTask(id);
    } catch (error) {
      if (!records.has(record)) return;
      if (!canRetry(error)) {
        markUnavailable(record, error.code ? error.message : "无法读取导入任务状态。");
        return;
      }
      showTaskStatus(record, "retrying", "暂时无法查询状态，将自动重试。");
      await new Promise(resolve => setTimeout(resolve, 3000));
      continue;
    }

    if (!records.has(record)) return;
    if (task.code === "task_not_found") {
      if (record.cancelPending) clearTask(record);
      else markUnavailable(record, task.message || "导入任务不存在。");
      return;
    }
    if (!isValidTask(task) || task.task_id !== id) {
      markUnavailable(record, "无效的导入任务状态。");
      return;
    }
    updateTask(record, task);
    if (isActive(task)) await new Promise(resolve => setTimeout(resolve, 1000));
  }
}

export function restoreTasks() {
  for (const record of readRecords(taskStorageKey).reverse()) {
    const task = record?.task;
    if (typeof record?.filename !== "string" || !isValidTask(task, savedStatuses)) continue;
    addTask(record.filename, task);
  }
  renderTaskList();
}

export async function uploadFile(file) {
  let task;
  try {
    task = await api.upload(file);
    if (!task.task_id) return task.message || "上传失败。";
  } catch (error) {
    return error.code ? error.message : "上传失败，请重试。";
  }
  addTask(file.name, task, file);
  renderTaskList();
  saveTasks();
}
