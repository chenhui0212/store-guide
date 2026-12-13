import {request} from "../shared/http.js";

const ingestionUrl = "/api/v1/ingestion";
const tasksUrl = ingestionUrl + "/tasks";

function taskUrl(id) {
  return tasksUrl + "/" + encodeURIComponent(id);
}

export function getGraph() {
  return request(ingestionUrl + "/graph");
}

export function upload(file) {
  const body = new FormData();
  body.append("file", file);
  return request(tasksUrl, {method: "POST", body});
}

export function getTask(id) {
  // 失败状态也带有已完成节点，仍需展示已执行的进度。
  return request(taskUrl(id), {
    cache: "no-store",
    signal: AbortSignal.timeout(8000),
  }, data => data.code === "success" || data.status === "failed" || data.code === "task_not_found");
}

export function cancelTask(id) {
  return request(taskUrl(id) + "/cancel", {
    method: "POST",
    signal: AbortSignal.timeout(8000),
  }, data => data.code === "success" || data.code === "task_not_found");
}
