const workflow = document.querySelector(".workflow");
const referenceFlow = document.querySelector("#reference-flow");
const flowMessage = document.querySelector("#flow-message");
const svgNamespace = "http://www.w3.org/2000/svg";
const verticalFlow = window.matchMedia("(max-width: 900px)");
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const previewStepMs = 3000;
const previewPauseMs = 3000;
let referenceDiagram;
let previewTimer;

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

  svg.setAttribute("viewBox", `0 0 ${bounds.width} ${bounds.height}`);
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
    for (const path of element.children) path.setAttribute("d", curve);
  }
}

const flowResizeObserver = new ResizeObserver(drawFlowEdges);

function mountReferenceFlow(businessEdges, nodeLabels) {
  const upload = referenceFlow.querySelector("[data-upload-step]");
  const uploadKey = Symbol();
  const businessColumns = groupFlowNodes(businessEdges);
  const columns = [[uploadKey], ...businessColumns];
  const edges = [...businessEdges, ...(businessColumns[0] ?? []).map(target => ({source: uploadKey, target}))];
  const lanes = Math.max(1, ...columns.map(column => column.length));
  referenceFlow.style.setProperty("--flow-columns", columns.length);
  referenceFlow.style.setProperty("--flow-rows", lanes * 2 - 1);

  const nodes = new Map();
  const steps = columns.flatMap((column, index) => column.map((id, lane) => {
    let step = upload;
    if (id !== uploadKey) {
      step = document.createElement("li");
      step.className = "flow-step";
      step.dataset.node = id;
      const dot = document.createElement("span");
      dot.className = "flow-dot";
      dot.setAttribute("aria-hidden", "true");
      const label = document.createElement("span");
      label.className = "flow-label";
      label.textContent = nodeLabels.get(id) ?? id;
      step.append(dot, label);
    }
    step.style.setProperty("--step-column", index + 1);
    step.style.setProperty("--step-row", lanes - column.length + lane * 2 + 1);
    nodes.set(id, step);
    return step;
  }));
  referenceFlow.querySelector(".flow-steps").replaceChildren(...steps);

  const svg = referenceFlow.querySelector(".flow-lines");
  const edgeViews = edges.map(({source, target}) => {
    const element = document.createElementNS(svgNamespace, "g");
    element.classList.add("flow-edge");
    const line = document.createElementNS(svgNamespace, "path");
    line.classList.add("flow-edge-line");
    const signal = document.createElementNS(svgNamespace, "path");
    signal.classList.add("flow-edge-signal");
    signal.setAttribute("pathLength", "1");
    element.append(line, signal);
    return {source, target, element};
  });
  svg.replaceChildren(...edgeViews.map(edge => edge.element));
  referenceDiagram = {columns, edges: edgeViews, nodes, svg};
  flowResizeObserver.observe(referenceFlow);
}

function renderReferenceStep(flow, currentColumn) {
  for (const [index, column] of flow.columns.entries()) {
    let state = "pending";
    if (index < currentColumn) state = "done";
    if (index === currentColumn) state = "running";
    for (const id of column) flow.nodes.get(id).dataset.state = state;
  }
  for (const {source, target, element} of flow.edges) {
    const sourceState = flow.nodes.get(source).dataset.state;
    element.dataset.state = sourceState === "done" ? flow.nodes.get(target).dataset.state : "pending";
  }
}

export function stopIngestionPreview() {
  window.clearTimeout(previewTimer);
}

export function playReferenceFlow() {
  stopIngestionPreview();
  const flow = referenceDiagram;
  if (!flow) return;
  if (!workflow.open || reducedMotion.matches || referenceFlow.closest("[hidden]")) {
    renderReferenceStep(flow, -1);
    return;
  }

  referenceFlow.style.setProperty("--flow-preview-step", `${previewStepMs}ms`);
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

reducedMotion.addEventListener("change", playReferenceFlow);
workflow.addEventListener("toggle", playReferenceFlow);

export function initializeFlow() {
  workflow.open = !verticalFlow.matches;
}

export function showFlow(edges, nodeLabels) {
  mountReferenceFlow(edges, nodeLabels);
  flowMessage.hidden = true;
  playReferenceFlow();
}

export function showFlowError() {
  flowMessage.textContent = "暂时无法加载导入流程。";
}
