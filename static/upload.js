const form = document.querySelector('#upload-form');
const fileInput = document.querySelector('#file');
const dropZone = document.querySelector('#drop-zone');
const uploadSelection = document.querySelector('#upload-selection');
const selectedFiles = document.querySelector('#selected-files');
const button = document.querySelector('#upload-button');
const uploadMessage = document.querySelector('#upload-message');
const tasksEmpty = document.querySelector('#tasks-empty');
const tasks = document.querySelector('#tasks');
const taskList = document.querySelector('#task-list');
const taskTemplate = document.querySelector('#task-template');
const referenceFlow = document.querySelector('#reference-flow');
const flowMessage = document.querySelector('#flow-message');
const taskStorageKey = 'store-guide.ingestion.tasks';
const taskRecords = new WeakMap();
const flowViews = new WeakMap();
const nodeLabels = new Map();
const svgNamespace = 'http://www.w3.org/2000/svg';
const verticalFlow = window.matchMedia('(max-width: 900px)');
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
const previewStepMs = 3000;
const previewPauseMs = 3000;
let flowDefinition;
let initialized = false;
let previewTimer;

const statusLabels = {
  queued: '排队中',
  running: '导入中',
  succeeded: '已完成',
  failed: '导入失败',
  retrying: '正在重试',
  unavailable: '查询失败',
};

const flowStates = { pending: '等待处理', running: '进行中', done: '已完成', failed: '失败' };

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

function drawFlowEdges(diagram) {
  const {edges, nodes, svg} = flowViews.get(diagram);
  const bounds = diagram.getBoundingClientRect();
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

const flowResizeObserver = new ResizeObserver(entries => {
  for (const entry of entries) drawFlowEdges(entry.target);
});

function mountFlow(diagram) {
  const upload = diagram.querySelector('[data-upload-step]');
  const uploadKey = Symbol();
  const { columns: businessColumns, edges: businessEdges } = flowDefinition;
  const columns = upload ? [[uploadKey], ...businessColumns] : businessColumns;
  const edges = upload
    ? [...businessEdges, ...(businessColumns[0] ?? []).map(target => ({source: uploadKey, target}))]
    : businessEdges;
  const lanes = Math.max(1, ...columns.map(column => column.length));
  diagram.style.setProperty('--flow-columns', Math.max(1, columns.length));
  diagram.style.setProperty('--flow-rows', lanes * 2 - 1);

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
      const caption = document.createElement('span');
      const label = document.createElement('span');
      label.className = 'flow-label';
      label.textContent = nodeLabels.get(id) ?? id;
      const duration = document.createElement('span');
      duration.className = 'flow-duration';
      duration.hidden = true;
      caption.append(label, duration);
      step.append(dot, caption);
    }
    step.style.setProperty('--step-column', index + 1);
    step.style.setProperty('--step-row', lanes - column.length + lane * 2 + 1);
    nodes.set(id, step);
    return step;
  }));
  diagram.querySelector('.flow-steps').replaceChildren(...steps);

  const svg = diagram.querySelector('.flow-lines');
  const edgeViews = edges.map(({source, target}) => {
    const element = document.createElementNS(svgNamespace, 'g');
    element.classList.add('flow-edge');
    const line = document.createElementNS(svgNamespace, 'path');
    line.classList.add('flow-edge-line');
    element.append(line);
    if (upload) {
      const signal = document.createElementNS(svgNamespace, 'path');
      signal.classList.add('flow-edge-signal');
      signal.setAttribute('pathLength', '1');
      element.append(signal);
    }
    return {source, target, element};
  });
  svg.replaceChildren(...edgeViews.map(edge => edge.element));
  flowViews.set(diagram, {columns, edges: edgeViews, nodes, svg});
  flowResizeObserver.observe(diagram);
}

function renderFlow(diagram, task) {
  const flow = flowViews.get(diagram);
  if (!flow) return;

  const completed = new Map();
  for (const node of task?.completed_nodes ?? []) {
    completed.set(node.name, (completed.get(node.name) ?? 0) + node.duration_seconds);
  }
  for (const [id, step] of flow.nodes) {
    let state = 'pending';
    if (completed.has(id)) {
      state = 'done';
    } else if (id === task?.stage) {
      state = task.status === 'failed' ? 'failed' : 'running';
    }
    const duration = step.querySelector('.flow-duration');
    const elapsed = completed.get(id);
    const time = elapsed === undefined ? '' : `${elapsed.toFixed(2)} 秒`;
    if (duration) {
      duration.hidden = !time;
      duration.textContent = time;
    }
    step.dataset.state = state;
    step.setAttribute('aria-current', state === 'running' ? 'step' : 'false');
    const label = step.querySelector('.flow-label').textContent;
    step.setAttribute('aria-label', [label, flowStates[state], time].filter(Boolean).join('，'));
  }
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

export function stopIngestionPreview() {
  window.clearTimeout(previewTimer);
}

function playReferenceFlow() {
  stopIngestionPreview();
  const flow = flowViews.get(referenceFlow);
  if (!flow) return;
  if (reducedMotion.matches || referenceFlow.closest('[hidden]')) {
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

function mountTaskFlow(card) {
  if (!flowDefinition?.columns.length) return;
  const workflow = card.querySelector('.task-workflow');
  const diagram = workflow.querySelector('.flow-diagram');
  workflow.hidden = false;
  mountFlow(diagram);
  renderFlow(diagram, taskRecords.get(card).task);
}

async function loadFlow() {
  try {
    const response = await fetch('/api/v1/ingestion/graph');
    const graph = await response.json();
    if (!response.ok || graph.code !== 'success') throw new Error('Graph request failed');
    for (const node of graph.nodes) nodeLabels.set(node.id, node.label);
    flowDefinition = {columns: groupFlowNodes(graph.edges), edges: graph.edges};
    mountFlow(referenceFlow);
    playReferenceFlow();
    for (const card of taskList.children) mountTaskFlow(card);
    flowMessage.hidden = true;
  } catch {
    flowMessage.textContent = '暂时无法加载导入流程。';
  }
}

function renderSelection() {
  const files = Array.from(fileInput.files);
  selectedFiles.replaceChildren(...files.map(file => {
    const item = document.createElement('li');
    item.textContent = file.name;
    return item;
  }));
  uploadSelection.hidden = files.length === 0;
}

function showUploadMessage(message, error = false) {
  uploadMessage.dataset.error = String(error);
  uploadMessage.textContent = message;
}

function showTaskStatus(card, state, message = '') {
  if (card.dataset.state !== state) {
    card.dataset.state = state;
    card.querySelector('.task-status').textContent = statusLabels[state];
  }
  const detail = card.querySelector('.task-message');
  detail.hidden = !message;
  if (detail.textContent !== message) {
    detail.textContent = message;
  }
}

function renderTask(card, task) {
  const showMessage = task.status === 'failed' || task.status === 'unavailable';
  showTaskStatus(card, task.status, showMessage ? task.message : '');
  renderFlow(card.querySelector('.flow-diagram'), task);
}

function saveTasks() {
  try {
    const records = Array.from(taskList.children, card => taskRecords.get(card));
    sessionStorage.setItem(taskStorageKey, JSON.stringify(records));
  } catch {
    // 浏览器限制存储时，任务状态仍可在当前页面查看。
  }
}

function updateTask(card, task) {
  const record = taskRecords.get(card);
  if (JSON.stringify(record.task) !== JSON.stringify(task)) {
    record.task = task;
    saveTasks();
  }
  renderTask(card, task);
}

function addTaskCard(filename, task) {
  const card = taskTemplate.content.firstElementChild.cloneNode(true);
  card.querySelector('.task-name').textContent = filename;
  taskRecords.set(card, {filename, task});
  taskList.prepend(card);
  tasksEmpty.hidden = true;
  tasks.hidden = false;
  renderTask(card, task);
  mountTaskFlow(card);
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
        || !Object.hasOwn(statusLabels, task.status)) continue;
    const card = addTaskCard(record.filename, task);
    if (task.status === 'queued' || task.status === 'running') void trackTask(card);
  }
}

async function trackTask(card) {
  const record = taskRecords.get(card);
  const url = `${form.action}/${encodeURIComponent(record.task.task_id)}`;
  while (true) {
    let delay = 1000;
    try {
      const response = await fetch(url, { cache: 'no-store', signal: AbortSignal.timeout(8000) });
      const task = await response.json();
      if (task.code === 'task_not_found') {
        updateTask(card, {
          ...record.task,
          status: 'unavailable',
          stage: null,
          message: task.message || '无法查询导入状态。',
        });
        return;
      }
      if (!response.ok || (task.code !== 'success' && task.status !== 'failed')) {
        throw new Error('Status request failed');
      }

      updateTask(card, task);
      if (task.status === 'succeeded' || task.status === 'failed') {
        return;
      }
    } catch {
      showTaskStatus(card, 'retrying', '暂时无法查询状态，将自动重试。');
      delay = 3000;
    }
    await new Promise(resolve => setTimeout(resolve, delay));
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

  const card = addTaskCard(file.name, task);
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

export function showIngestion() {
  if (initialized) {
    playReferenceFlow();
    return;
  }

  initialized = true;
  restoreTasks();
  void loadFlow();
}
