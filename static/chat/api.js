import {request} from "../shared/http.js";

const queryUrl = "/api/v1/query";
const sessionsUrl = queryUrl + "/sessions";

function sessionUrl(id) {
  return sessionsUrl + "/" + encodeURIComponent(id);
}

function sendJson(url, method, data) {
  return request(url, {
    method,
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data),
  });
}

export function listSessions(offset) {
  return request(sessionsUrl + "?offset=" + offset);
}

export function listTurns(sessionId, beforeId = null) {
  const url = sessionUrl(sessionId) + "/turns";
  return request(beforeId === null ? url : url + "?before_id=" + beforeId);
}

export function renameSession(id, title) {
  return sendJson(sessionUrl(id), "PATCH", {title});
}

export function deleteSession(id) {
  return request(sessionUrl(id), {method: "DELETE"});
}

export function ask(sessionId, question) {
  const url = sessionId ? sessionUrl(sessionId) : queryUrl;
  return sendJson(url + "/turns", "POST", {question});
}

export function subscribe(taskId) {
  return new EventSource(queryUrl + "/tasks/" + encodeURIComponent(taskId));
}
