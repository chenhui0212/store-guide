import {readRecords, saveRecords} from "../shared/storage.js";
import {listTurns, subscribe} from "./api.js";

const taskStorageKey = "store-guide.query.tasks";

export function saveTasks(sessions) {
  const records = [];
  for (const session of sessions) {
    // 连接中断后仍可用原任务编号重连。
    const task = session.task ?? session.failure;
    if (!task?.taskId) continue;
    records.push({
      session_id: session.session_id,
      task_id: task.taskId,
      question: task.question,
      firstTurn: task.firstTurn,
    });
  }
  saveRecords(taskStorageKey, records);
}

export function savedTasks() {
  return readRecords(taskStorageKey).filter(record => {
    const {session_id, task_id, question, firstTurn} = record ?? {};
    return typeof session_id === "string" && session_id && typeof task_id === "string" && task_id
      && typeof question === "string" && typeof firstTurn === "boolean";
  });
}

export async function resolveTurn({session_id, task}, reply) {
  const result = await waitForTask(task.taskId, reply);
  if (result.turn) return result.turn;

  // 任务过期或读取结果失败时，回答可能已写入会话。
  if (result.code === "query_task_not_found" || result.code === "chat_storage_error") {
    const history = await listTurns(session_id);
    const turn = history.turns.find(entry => entry.task_id === task.taskId);
    if (turn) return turn;
  }

  // 只有确认任务失败或历史中没有回答，才允许重新提交。连接和查询异常保留原编号。
  task.taskId = null;
  const error = new Error(result.message || "回复生成失败，请重试。");
  error.code = result.code;
  throw error;
}

// 每个任务独立持有 SSE 连接，重连时服务端会先下发完整预览。
function waitForTask(taskId, reply) {
  return new Promise((resolve, reject) => {
    const source = subscribe(taskId);
    let answer = "";
    let reconnectTimer;

    function finish(callback, value) {
      clearTimeout(reconnectTimer);
      source.close();
      callback(value);
    }

    source.onopen = () => {
      clearTimeout(reconnectTimer);
      reconnectTimer = undefined;
      reply.connected();
    };
    source.onerror = () => {
      const error = new Error("进度连接已断开，请重试。");
      if (source.readyState === EventSource.CLOSED) {
        finish(reject, error);
        return;
      }
      reply.reconnecting();
      reconnectTimer ??= setTimeout(() => finish(reject, error), 30000);
    };
    source.addEventListener("status", (event) => {
      try {
        const progress = JSON.parse(event.data);
        if (progress.status === "succeeded" || progress.status === "failed") {
          finish(resolve, progress);
        } else {
          reply.status(progress.message);
        }
      } catch {
        finish(reject, new Error("无法读取查询进度，请重试。"));
      }
    });
    source.addEventListener("answer_preview", (event) => {
      try {
        const {text, append} = JSON.parse(event.data);
        answer = append ? answer + text : text;
        reply.preview(answer);
      } catch {
        finish(reject, new Error("无法读取回答预览，请重试。"));
      }
    });
  });
}
