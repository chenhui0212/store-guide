const form = document.querySelector('#upload-form');
const fileInput = document.querySelector('#file');
const dropZone = document.querySelector('#drop-zone');
const uploadSelection = document.querySelector('#upload-selection');
const selectedFiles = document.querySelector('#selected-files');
const button = document.querySelector('#upload-button');
const uploadMessage = document.querySelector('#upload-message');
const tasksEmpty = document.querySelector('#tasks-empty');
const taskCount = document.querySelector('#task-count');
const taskList = document.querySelector('#task-list');
const taskTemplate = document.querySelector('#task-template');
const clearCompletedButton = document.querySelector('#clear-completed-tasks');
const workflow = document.querySelector('.workflow');
const referenceFlow = document.querySelector('#reference-flow');
const flowMessage = document.querySelector('#flow-message');
const taskStorageKey = 'store-guide.ingestion.tasks';
const taskRecords = new Map();
const nodeLabels = new Map();
const svgNamespace = 'http://www.w3.org/2000/svg';
const verticalFlow = window.matchMedia('(max-width: 900px)');
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
const previewStepMs = 3000;
const previewPauseMs = 3000;
let referenceDiagram;
let initialized = false;
let previewTimer;

const taskStatuses = {
  queued: {label: '排队中', icon: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 7v5l3 2'},
  running: {label: '导入中', icon: ''},
  succeeded: {label: '已完成', icon: 'm5 12 4 4L19 6'},
  failed: {label: '导入失败', icon: 'm6 6 12 12M18 6 6 18'},
  retrying: {label: '正在重试', icon: 'M20 5v5h-5m5 0A8 8 0 1 0 20 15'},
  unavailable: {label: '查询失败', icon: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 8v5m0 3h.01'},
};

function taskUrl(taskId) {
  return `${form.action}/${encodeURIComponent(taskId)}`;
}

function isTaskActive(status) {
  return status === 'queued' || status === 'running';
}

function taskPriority(task) {
  if (task.status === 'queued') return 1;
  return task.status === 'succeeded' ? 2 : 0;
}

function groupFlowNodes(edges) {
  const pending = new Set(edges.flatMap(edge => [edge.source, edge.target]));
  const columns = [];
  while (pending.size) {
    const ready = [...pending].filter(id => !edges.some(edge => edge.target === id && pending.has(edge.source)));
    if (ready.length === 0) {
      columns.push([...pending]);
      break;
    }
    for (const id of ready) pending.delete(id);
    columns.push(ready);
  }
  return columns;
}

function drawFlowEdges() {
  const {edges, nodes, svg} = referenceDiagram;
  const bounds = referenceFlow.getBoundingClientRect();
  if (!bounds.width || !bounds.height) return;

  svg.setAttribute('viewBox', `0 0 ${bounds.width} ${bounds.height}`);
  const points = new Map([...nodes].map(([id, step]) => {
    const rect = step.firstElementChild.getBoundingClientRect();
    return [id, {x: rect.left - bounds.left + rect.width / 2, y: rect.top - bounds.top + rect.height / 2}];
  }));

  for (const {source, target, element} of edges) {
    const from = points.get(source);
    const to = points.get(target);
    const dx = verticalFlow.matches ? 0 : (to.x - from.x) / 2;
    const dy = verticalFlow.matches ? (to.y - from.y) / 2 : 0;
    const curve = `M ${from.x} ${from.y} C ${from.x + dx} ${from.y + dy} ${to.x - dx} ${to.y - dy} ${to.x} ${to.y}`;
    for (const path of element.children) path.setAttribute('d', curve);
  }
}

const flowResizeObserver = new ResizeObserver(drawFlowEdges);

function mountReferenceFlow(businessEdges) {
  const upload = referenceFlow.querySelector('[data-upload-step]');
  const uploadKey = Symbol();
  const businessColumns = groupFlowNodes(businessEdges);
  const columns = [[uploadKey], ...businessColumns];
  const edges = [...businessEdges, ...(businessColumns[0] ?? []).map(target => ({source: uploadKey, target}))];
  const lanes = Math.max(1, ...columns.map(column => column.length));
  referenceFlow.style.setProperty('--flow-columns', columns.length);
  referenceFlow.style.setProperty('--flow-rows', lanes * 2 - 1);

  const nodes = new Map();
  const steps = columns.flatMap((column, index) => column.map((id, lane) => {
    let step = upload;
    if (id !== uploadKey) {
      step = document.createElement('li');
      step.className = 'flow-step';
      step.dataset.node = id;
      const dot = document.createElement('span');
      dot.className = 'flow-dot';
      dot.setAttribute('aria-hidden', 'true');
      const label = document.createElement('span');
      label.className = 'flow-label';
      label.textContent = nodeLabels.get(id) ?? id;
      step.append(dot, label);
    }
    step.style.setProperty('--step-column', index + 1);
    step.style.setProperty('--step-row', lanes - column.length + lane * 2 + 1);
    nodes.set(id, step);
    return step;
  }));
  referenceFlow.querySelector('.flow-steps').replaceChildren(...steps);

  const svg = referenceFlow.querySelector('.flow-lines');
  const edgeViews = edges.map(({source, target}) => {
    const element = document.createElementNS(svgNamespace, 'g');
    element.classList.add('flow-edge');
    const line = document.createElementNS(svgNamespace, 'path');
    line.classList.add('flow-edge-line');
    const signal = document.createElementNS(svgNamespace, 'path');
    signal.classList.add('flow-edge-signal');
    signal.setAttribute('pathLength', '1');
    element.append(line, signal);
    return {source, target, element};
  });
  svg.replaceChildren(...edgeViews.map(edge => edge.element));
  referenceDiagram = {columns, edges: edgeViews, nodes, svg};
  flowResizeObserver.observe(referenceFlow);
}

function renderReferenceStep(flow, currentColumn) {
  for (const [index, column] of flow.columns.entries()) {
    let state = 'pending';
    if (index < currentColumn) state = 'done';
    if (index === currentColumn) state = 'running';
    for (const id of column) flow.nodes.get(id).dataset.state = state;
  }
  for (const {source, target, element} of flow.edges) {
    const sourceState = flow.nodes.get(source).dataset.state;
    element.dataset.state = sourceState === 'done' ? flow.nodes.get(target).dataset.state : 'pending';
  }
}

function stopIngestionPreview() {
  window.clearTimeout(previewTimer);
}

function playReferenceFlow() {
  stopIngestionPreview();
  const flow = referenceDiagram;
  if (!flow) return;
  if (!workflow.open || reducedMotion.matches || referenceFlow.closest('[hidden]')) {
    renderReferenceStep(flow, -1);
    return;
  }

  referenceFlow.style.setProperty('--flow-preview-step', `${previewStepMs}ms`);
  let column = 0;
  function advance() {
    renderReferenceStep(flow, column);
    if (column === flow.columns.length) {
      previewTimer = window.setTimeout(playReferenceFlow, previewPauseMs);
      return;
    }

    column += 1;
    previewTimer = window.setTimeout(advance, previewStepMs);
  }
  advance();
}

reducedMotion.addEventListener('change', playReferenceFlow);
workflow.addEventListener('toggle', playReferenceFlow);

async function loadFlow() {
  try {
    const response = await fetch('/api/v1/ingestion/graph');
    const graph = await response.json();
    if (!response.ok || graph.code !== 'success') throw new Error('Graph request failed');
    for (const node of graph.nodes) nodeLabels.set(node.id, node.label);
    mountReferenceFlow(graph.edges);
    playReferenceFlow();
    for (const card of taskList.children) renderTaskTimeline(taskRecords.get(card));
    flowMessage.hidden = true;
  } catch {
    flowMessage.textContent = '暂时无法加载导入流程。';
  }
}

function renderSelection() {
  const files = Array.from(fileInput.files);
  selectedFiles.replaceChildren(...files.map((file, index) => {
    const item = document.createElement('li');
    const name = document.createElement('span');
    name.textContent = file.name;
    name.title = file.name;
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.textContent = '×';
    remove.setAttribute('aria-label', '移除文件「' + file.name + '」');
    remove.addEventListener('click', () => {
      if (fileInput.disabled) return;
      const remaining = new DataTransfer();
      files.forEach((entry, i) => { if (i !== index) remaining.items.add(entry); });
      fileInput.files = remaining.files;
      renderSelection();
    });
    item.append(name, remove);
    return item;
  }));
  uploadSelection.hidden = files.length === 0;
}

function showUploadMessage(message, error = false) {
  uploadMessage.dataset.error = String(error);
  uploadMessage.textContent = message;
}

function showTaskStatus(card, state, message = '') {
  const record = taskRecords.get(card);
  if (card.dataset.state !== state) {
    card.dataset.state = state;
    const status = card.querySelector('.task-status');
    const {label, icon} = taskStatuses[state];
    status.title = label;
    status.querySelector('path').setAttribute('d', icon);
    status.querySelector('[role="status"]').textContent = label;
    card.querySelector('.task-actions').hidden = state === 'running' || state === 'retrying';
    card.querySelector('.task-cancel').hidden = state !== 'queued';
    card.querySelector('.task-delete').hidden = state === 'queued';
    card.querySelector('.task-retry').hidden = !record.file || (state !== 'failed' && state !== 'unavailable');
  }
  const detail = card.querySelector('.task-message');
  detail.hidden = !message;
  if (detail.textContent !== message) {
    detail.textContent = message;
    positionTaskTimeline(record);
  }
}

function renderTaskStatus(card, task) {
  if (task.status === 'queued') {
    showTaskStatus(card, task.status, '文件已上传，正在排队等待导入。');
    return;
  }
  const showMessage = task.status === 'failed' || task.status === 'unavailable';
  showTaskStatus(card, task.status, showMessage ? task.message : '');
}

function createTaskStep(name, state, detail) {
  const step = document.createElement('li');
  step.className = 'task-step';
  step.dataset.state = state;
  if (state === 'running') step.setAttribute('aria-current', 'step');

  const label = document.createElement('span');
  label.textContent = nodeLabels.get(name) ?? name;
  const status = document.createElement('span');
  status.className = 'task-step-detail';
  status.textContent = detail;
  step.append(label, status);
  return step;
}

function positionTaskTimeline(record) {
  const {timeline, following, scrollTop} = record;
  if (timeline.clientHeight) timeline.scrollTop = following ? timeline.scrollHeight : scrollTop;
}

function renderTaskTimeline(record) {
  const {timeline, task} = record;
  const completed = task.completed_nodes ?? [];
  const steps = completed.map(({name, duration_seconds}) => createTaskStep(name, 'done', `${duration_seconds.toFixed(2)} 秒`));
  if (task.stage && task.stage !== completed.at(-1)?.name) {
    if (task.status === 'running') steps.push(createTaskStep(task.stage, 'running', task.stage_detail || '进行中'));
    if (task.status === 'failed') steps.push(createTaskStep(task.stage, 'failed', '失败'));
  }
  timeline.querySelector('.task-steps').replaceChildren(...steps);
  timeline.hidden = steps.length === 0;
  positionTaskTimeline(record);
}

function renderTaskList() {
  closeTaskMenu();
  const entries = [...taskRecords].reverse().sort(([, first], [, second]) => taskPriority(first.task) - taskPriority(second.task));
  taskCount.textContent = entries.length;
  tasksEmpty.hidden = entries.length > 0;
  clearCompletedButton.disabled = !entries.some(([, record]) => record.task.status === 'succeeded');

  for (const [index, [card, record]] of entries.entries()) {
    const current = taskList.children[index];
    if (current !== card) taskList.insertBefore(card, current);
    positionTaskTimeline(record);
  }
}

clearCompletedButton.addEventListener('click', () => {
  for (const [card, record] of taskRecords) {
    if (record.task.status !== 'succeeded') continue;
    taskRecords.delete(card);
    card.remove();
  }
  renderTaskList();
  saveTasks();
});

function saveTasks() {
  try {
    const records = Array.from(taskRecords.values(), ({filename, task}) => ({filename, task})).reverse();
    sessionStorage.setItem(taskStorageKey, JSON.stringify(records));
  } catch {
    // 浏览器限制存储时，任务状态仍可在当前页面查看。
  }
}

function updateTask(card, task) {
  const record = taskRecords.get(card);
  renderTaskStatus(card, task);
  if (JSON.stringify(record.task) === JSON.stringify(task)) return;

  const orderChanged = taskPriority(record.task) !== taskPriority(task);
  record.task = task;
  if (task.status === 'succeeded') record.file = null;
  saveTasks();
  renderTaskTimeline(record);
  if (orderChanged) renderTaskList();
}

function bindTaskActions(card, filename) {
  const trigger = card.querySelector('.task-more');
  const menu = card.querySelector('.task-menu');
  trigger.setAttribute('aria-label', `任务操作「${filename}」`);
  trigger.popoverTargetElement = menu;

  menu.addEventListener('beforetoggle', (event) => {
    if (event.newState !== 'open') return;
    const bounds = trigger.getBoundingClientRect();
    const right = Math.max(8, document.documentElement.clientWidth - bounds.right);
    const spaceBelow = window.innerHeight - bounds.bottom;
    menu.style.inset = spaceBelow >= 84
      ? `${bounds.bottom + 5}px ${right}px auto auto`
      : `auto ${right}px ${window.innerHeight - bounds.top + 5}px auto`;
  });
  menu.querySelector('.task-cancel').addEventListener('click', () => void cancelTask(card));
  menu.querySelector('.task-retry').addEventListener('click', () => void retryTask(card));
  menu.querySelector('.task-delete').addEventListener('click', () => removeTaskCard(card));
}

function removeTaskCard(card) {
  taskRecords.delete(card);
  card.remove();
  renderTaskList();
  saveTasks();
}

async function cancelTask(card) {
  const record = taskRecords.get(card);
  if (record?.task.status !== 'queued' || record.cancelPending) return;
  const trigger = card.querySelector('.task-more');
  const fallbackMessage = '取消任务失败，请重试。';
  closeTaskMenu();
  record.cancelPending = true;
  trigger.disabled = true;
  try {
    const response = await fetch(`${taskUrl(record.task.task_id)}/cancel`, {
      method: 'POST', signal: AbortSignal.timeout(8000),
    });
    const result = await response.json();
    if (!taskRecords.has(card)) return;
    if (!response.ok || (result.code !== 'success' && result.code !== 'task_not_found')) {
      throw new Error(result.message || fallbackMessage);
    }
    removeTaskCard(card);
  } catch (error) {
    if (taskRecords.has(card)) showTaskStatus(card, card.dataset.state, error.message || fallbackMessage);
  } finally {
    record.cancelPending = false;
    trigger.disabled = false;
  }
}

async function retryTask(card) {
  const record = taskRecords.get(card);
  const trigger = card.querySelector('.task-more');
  if (!record?.file || trigger.disabled) return;
  closeTaskMenu();
  trigger.disabled = true;
  try {
    const error = await uploadFile(record.file);
    showTaskStatus(card, record.task.status, error || record.task.message);
  } finally {
    trigger.disabled = false;
  }
}

function closeTaskMenu() {
  taskList.querySelector('.task-menu:popover-open')?.hidePopover();
}

window.addEventListener('scroll', closeTaskMenu);
window.addEventListener('resize', closeTaskMenu);

function addTaskCard(filename, task, file = null) {
  const card = taskTemplate.content.firstElementChild.cloneNode(true);
  const name = card.querySelector('.task-name');
  name.textContent = filename;
  name.title = filename;
  bindTaskActions(card, filename);
  const timeline = card.querySelector('.task-timeline');
  timeline.setAttribute('aria-label', `${filename}的导入步骤`);
  const record = {filename, task, file, timeline, following: true, scrollTop: 0};
  taskRecords.set(card, record);
  timeline.addEventListener('scroll', () => {
    if (!timeline.clientHeight) return;
    record.scrollTop = timeline.scrollTop;
    record.following = timeline.scrollHeight - timeline.clientHeight - record.scrollTop <= 6;
  }, {passive: true});
  taskList.prepend(card);
  renderTaskStatus(card, task);
  renderTaskTimeline(record);
  return card;
}

function restoreTasks() {
  let records;
  try {
    records = JSON.parse(sessionStorage.getItem(taskStorageKey) ?? '[]');
  } catch {
    return;
  }
  if (!Array.isArray(records)) return;

  for (const record of records.reverse()) {
    const task = record?.task;
    if (typeof record?.filename !== 'string' || typeof task?.task_id !== 'string'
        || !Object.hasOwn(taskStatuses, task.status)) continue;
    const card = addTaskCard(record.filename, task);
    if (isTaskActive(task.status)) void trackTask(card);
  }
  renderTaskList();
}

async function trackTask(card) {
  const record = taskRecords.get(card);
  const url = taskUrl(record.task.task_id);
  while (taskRecords.has(card) && isTaskActive(record.task.status)) {
    let delay = 1000;
    try {
      const response = await fetch(url, { cache: 'no-store', signal: AbortSignal.timeout(8000) });
      const task = await response.json();
      if (!taskRecords.has(card)) return;
      if (task.code === 'task_not_found') {
        if (record.cancelPending) {
          removeTaskCard(card);
          return;
        }
        updateTask(card, {
          ...record.task,
          status: 'unavailable',
          stage: null,
          message: task.message || '无法查询导入状态。',
        });
        return;
      }
      if (!response.ok || !Object.hasOwn(taskStatuses, task.status)
          || (task.code !== 'success' && task.status !== 'failed')) {
        throw new Error('Status request failed');
      }

      updateTask(card, task);
    } catch {
      if (!taskRecords.has(card)) return;
      showTaskStatus(card, 'retrying', '暂时无法查询状态，将自动重试。');
      delay = 3000;
    }
    if (isTaskActive(record.task.status)) await new Promise(resolve => setTimeout(resolve, delay));
  }
}

async function uploadFile(file) {
  const formData = new FormData();
  formData.append('file', file);

  let task;
  try {
    const response = await fetch(form.action, { method: 'POST', body: formData });
    task = await response.json();
    if (!response.ok || task.code !== 'success' || !task.task_id) {
      return task.message || '上传失败。';
    }
  } catch {
    return '上传失败，请重试。';
  }

  const card = addTaskCard(file.name, task, file);
  renderTaskList();
  saveTasks();
  void trackTask(card);
}

fileInput.addEventListener('change', renderSelection);

dropZone.addEventListener('dragover', event => {
  if (!event.dataTransfer.types.includes('Files')) return;
  event.preventDefault();
  event.dataTransfer.dropEffect = button.disabled ? 'none' : 'copy';
  if (!button.disabled) dropZone.dataset.dragging = '';
});

dropZone.addEventListener('dragleave', event => {
  if (!dropZone.contains(event.relatedTarget)) delete dropZone.dataset.dragging;
});

dropZone.addEventListener('drop', event => {
  event.preventDefault();
  delete dropZone.dataset.dragging;
  if (button.disabled || event.dataTransfer.files.length === 0) return;
  fileInput.files = event.dataTransfer.files;
  renderSelection();
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  const files = Array.from(fileInput.files);
  if (files.length === 0 || button.disabled) {
    return;
  }

  button.disabled = true;
  fileInput.disabled = true;
  const failures = [];
  try {
    for (const [index, file] of files.entries()) {
      showUploadMessage(`正在上传 ${index + 1}/${files.length} · ${file.name}`);
      const error = await uploadFile(file);
      if (error) {
        failures.push(`${file.name} · ${error}`);
      }
    }

    const accepted = files.length - failures.length;
    if (accepted > 0) {
      form.reset();
      renderSelection();
    }
    if (failures.length > 0) {
      showUploadMessage([`已提交 ${accepted}/${files.length} 个文件`, ...failures].join('\n'), true);
    } else {
      showUploadMessage('');
    }
  } finally {
    button.disabled = false;
    fileInput.disabled = false;
  }
});

export function hideIngestion() {
  stopIngestionPreview();
  closeTaskMenu();
}

export function showIngestion() {
  if (initialized) {
    for (const card of taskList.children) positionTaskTimeline(taskRecords.get(card));
    playReferenceFlow();
    return;
  }

  initialized = true;
  workflow.open = !verticalFlow.matches;
  restoreTasks();
  void loadFlow();
}
