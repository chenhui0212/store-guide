import {getGraph} from "./api.js";
import {initializeFlow, playReferenceFlow, showFlow, showFlowError, stopIngestionPreview} from "./flow.js";
import {positionTimelines, restoreTasks, setNodeLabels, uploadFile} from "./tasks.js";

const form = document.querySelector("#upload-form");
const fileInput = document.querySelector("#file");
const dropZone = document.querySelector("#drop-zone");
const uploadSelection = document.querySelector("#upload-selection");
const selectedFiles = document.querySelector("#selected-files");
const button = document.querySelector("#upload-button");
const uploadMessage = document.querySelector("#upload-message");
let initialized = false;
let flowRequest;

async function loadFlow() {
  try {
    const {nodes, edges} = await getGraph();
    const labels = new Map(nodes.map(node => [node.id, node.label]));
    showFlow(edges, labels);
    setNodeLabels(labels);
  } catch {
    flowRequest = null;
    showFlowError();
  }
}

function setSelectedFiles(files) {
  const selection = new DataTransfer();
  for (const file of files) selection.items.add(file);
  fileInput.files = selection.files;
  renderSelection();
}

function renderSelection() {
  const files = Array.from(fileInput.files);
  selectedFiles.replaceChildren(...files.map((file, index) => {
    const item = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = file.name;
    name.title = file.name;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "×";
    remove.setAttribute("aria-label", "移除文件「" + file.name + "」");
    remove.addEventListener("click", () => {
      if (fileInput.disabled) return;
      setSelectedFiles(files.filter((_, i) => i !== index));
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

fileInput.addEventListener("change", renderSelection);

dropZone.addEventListener("dragover", event => {
  if (!event.dataTransfer.types.includes("Files")) return;
  event.preventDefault();
  event.dataTransfer.dropEffect = button.disabled ? "none" : "copy";
  if (!button.disabled) dropZone.dataset.dragging = "";
});

dropZone.addEventListener("dragleave", event => {
  if (!dropZone.contains(event.relatedTarget)) delete dropZone.dataset.dragging;
});

dropZone.addEventListener("drop", event => {
  event.preventDefault();
  delete dropZone.dataset.dragging;
  if (button.disabled || event.dataTransfer.files.length === 0) return;
  fileInput.files = event.dataTransfer.files;
  renderSelection();
});

form.addEventListener("submit", async event => {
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
      if (error) failures.push({file, error});
    }

    if (failures.length) {
      setSelectedFiles(failures.map(({file}) => file));
      const messages = failures.map(({file, error}) => `${file.name} · ${error}`);
      showUploadMessage([`已提交 ${files.length - failures.length}/${files.length} 个文件`, ...messages].join("\n"), true);
    } else {
      form.reset();
      renderSelection();
      showUploadMessage("");
    }
  } finally {
    button.disabled = false;
    fileInput.disabled = false;
  }
});

export {stopIngestionPreview as hideIngestion};

export function showIngestion() {
  if (initialized) {
    positionTimelines();
    playReferenceFlow();
  } else {
    initialized = true;
    initializeFlow();
    restoreTasks();
  }
  flowRequest ??= loadFlow();
}
