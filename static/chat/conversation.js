const chatView = document.querySelector("#chat-view");
const examples = document.querySelectorAll(".examples button");
const title = document.querySelector("#conversation-title");
const transcript = document.querySelector("#transcript");
const older = document.querySelector("#older");
const emptyChat = document.querySelector("#empty-chat");
const turns = document.querySelector("#turns");
const composer = document.querySelector("#composer");
const questionInput = document.querySelector("#question");
const send = document.querySelector("#send");
const statusMessage = document.querySelector("#status");

let following = true;
let lastScrollTop = 0;

transcript.addEventListener("scroll", () => {
  if (chatView.hidden) return;
  const {scrollHeight, clientHeight, scrollTop} = transcript;
  if (scrollHeight - clientHeight - scrollTop <= 24) following = true;
  else if (scrollTop < lastScrollTop) following = false;
  lastScrollTop = scrollTop;
}, {passive: true});

// 预览换行、Markdown 渲染和图片加载都可能改变消息高度。
const turnsObserver = new ResizeObserver(() => {
  if (following && !chatView.hidden) scrollToLatestTurn();
});
turnsObserver.observe(turns);

function scrollToLatestTurn() {
  following = true;
  transcript.scrollTop = transcript.scrollHeight;
  lastScrollTop = transcript.scrollTop;
}

export function showStatus(message, error = false, target = statusMessage) {
  target.textContent = message;
  target.toggleAttribute("data-error", error);
}

export function clearStatus(message, target = statusMessage) {
  if (target.textContent === message) showStatus("", false, target);
}

export function turnElement(turn) {
  const element = document.createElement("div");
  element.className = "turn";
  const question = document.createElement("div");
  question.className = "bubble question";
  question.textContent = turn.question;
  element.append(question);
  if (turn.answer_html !== undefined) {
    const answer = document.createElement("div");
    answer.className = "bubble answer";
    answer.innerHTML = turn.answer_html;
    if (turn.answer_type === "item_clarification") answer.classList.add("item-clarification");
    element.append(answer);
  }
  return element;
}

function answerPreviewText(answer) {
  const text = answer.replace(/\[\[IMAGE_\d+]]/g, "");
  const start = text.lastIndexOf("[[");
  if (start >= 0) {
    const suffix = text.slice(start);
    if ("[[IMAGE_".startsWith(suffix) || /^\[\[IMAGE_\d*]?$/.test(suffix)) {
      return text.slice(0, start);
    }
  }
  return text.endsWith("[") ? text.slice(0, -1) : text;
}

export function addReplyProgress(turn) {
  const bubble = document.createElement("div");
  bubble.className = "bubble answer";
  const preview = document.createElement("div");
  preview.className = "reply-preview";
  preview.hidden = true;
  const indicator = document.createElement("div");
  indicator.className = "reply-progress";
  const label = document.createElement("span");
  label.textContent = "正在提交问题";
  const dots = document.createElement("span");
  dots.className = "reply-dots";
  dots.setAttribute("aria-hidden", "true");
  dots.append(document.createElement("span"), document.createElement("span"), document.createElement("span"));
  indicator.append(label, dots);
  bubble.append(preview, indicator);
  turn.append(bubble);

  let latestAnswer = "";
  let frame = null;
  let reconnecting = false;

  function renderPreview() {
    frame = null;
    const text = answerPreviewText(latestAnswer);
    if (!text.trim()) return;
    if (preview.textContent !== text) preview.textContent = text;
    if (preview.hidden) {
      preview.hidden = false;
      indicator.hidden = !reconnecting;
    }
  }

  return {
    status(message) {
      label.textContent = message;
    },
    connected() {
      reconnecting = false;
      indicator.hidden = !preview.hidden;
    },
    reconnecting() {
      reconnecting = true;
      label.textContent = "正在重新连接进度";
      indicator.hidden = false;
    },
    preview(answer) {
      latestAnswer = answer;
      frame ??= requestAnimationFrame(renderPreview);
    },
    dispose() {
      if (frame !== null) cancelAnimationFrame(frame);
    },
  };
}

export function setTitle(name) {
  title.textContent = name;
}

export function setBusy(busy, answering) {
  older.disabled = busy;
  for (const control of [questionInput, send, ...examples]) control.disabled = busy || answering;
}

export function setInput(question, error = "") {
  questionInput.value = question;
  showStatus(error, Boolean(error));
}

export function focusInput() {
  questionInput.focus();
}

export function showTurns(history, pending = null, hasOlder = false) {
  turns.replaceChildren(...history.map(turnElement));
  if (pending) turns.append(pending);
  older.hidden = !hasOlder;
  emptyChat.hidden = turns.childElementCount > 0;
  scrollToLatestTurn();
}

export function showOlder(history, hasOlder) {
  const previousHeight = transcript.scrollHeight;
  turns.prepend(...history.map(turnElement));
  older.hidden = !hasOlder;
  transcript.scrollTop += transcript.scrollHeight - previousHeight;
}

export function addPending(element) {
  turns.append(element);
  emptyChat.hidden = true;
  setInput("");
  scrollToLatestTurn();
}

export function removePending(element) {
  element.remove();
  emptyChat.hidden = turns.childElementCount > 0;
}

export function bindConversation({onSend, onOlder}) {
  older.addEventListener("click", onOlder);
  for (const example of examples) {
    example.addEventListener("click", () => {
      questionInput.value = example.textContent.trim();
      questionInput.focus();
    });
  }

  questionInput.addEventListener("keydown", (event) => {
    // 某些浏览器在输入法确认候选字时仅用 229 标记组合输入。
    if (event.key !== "Enter" || event.shiftKey || event.isComposing || event.keyCode === 229) return;
    event.preventDefault();
    if (!event.repeat && !send.disabled) composer.requestSubmit(send);
  });

  composer.addEventListener("submit", (event) => {
    event.preventDefault();
    const question = questionInput.value.trim();
    if (question && !send.disabled) onSend(question);
  });
}
