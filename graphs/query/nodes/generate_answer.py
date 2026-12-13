import re

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage

from core.exceptions import LLMError
from domain.chat import AnswerType
from domain.item_matching import ItemMatch
from graphs.query.events import report_answer_delta, report_query_progress
from graphs.query.state import QueryState
from infrastructure.models.chat import get_chat_model
from infrastructure.storage.postgres_chat_store import get_chat_history_store
from prompts.query import ANSWER_SYSTEM_PROMPT, ANSWER_USER_PROMPT
from utils.images import HTML_IMAGE_RE, escape_markdown_alt, html_image_attributes

_NO_ITEM_ANSWER = "请问您想咨询哪款商品？您可以告诉我具体的商品名称或型号。"
_MARKDOWN_IMAGE_RE = re.compile(
    r"!\[(?P<caption>(?:\\.|[^]\\\r\n])*)]\([ \t]*"
    r"(?P<target><[^<>\r\n]+>|[^()\s]+)[ \t]*\)"
)
_REFERENCE_IMAGE_RE = re.compile(
    rf"(?:{_MARKDOWN_IMAGE_RE.pattern})|(?P<html>{HTML_IMAGE_RE.pattern})",
    re.IGNORECASE,
)
_IMAGE_REFERENCE_RE = re.compile(r"\[\[IMAGE_\d+]]")


def generate_answer(state: QueryState) -> dict[str, str]:
    """生成答案"""
    report_query_progress("running", "正在生成回复")
    matches = state["item_matches"]
    pending = [match for match in matches if not match["confirmed"]]
    missing = [match["mention"] for match in pending if not match["options"]]
    answer_type: AnswerType = "text"
    if not matches:
        answer = _NO_ITEM_ANSWER
    elif missing:
        names = "、".join(f"「{mention}」" for mention in missing)
        answer = f"关于{names}，您方便补充一下商品的品牌、型号或品类吗？我再帮您查找。"
    elif pending:
        answer_type = "item_clarification"
        answer = _clarify_items(pending)
    else:
        answer = _answer_from_references(state)

    _save_chat_messages(answer, answer_type, state)
    return {"answer": answer, "answer_type": answer_type}


def _clarify_items(pending: list[ItemMatch]) -> str:
    lines = ["我为您找到了以下可能相关的商品。"]
    for match in pending:
        lines.append(f"\n「{match['mention']}」的候选商品\n")
        lines.extend(f"{number}. {name}" for number, name in enumerate(match["options"], 1))

    lines.append("\n**回复对应编号即可**。如果都不符合，麻烦您再补充一下品牌、型号或品类。")
    return "\n".join(lines)


def _answer_from_references(state: QueryState) -> str:
    item_names = [match["confirmed"] for match in state["item_matches"]]
    references, images = _build_references(state["reranked_chunks"])
    answer_parts: list[str] = []
    try:
        for chunk in get_chat_model().stream([
            SystemMessage(ANSWER_SYSTEM_PROMPT),
            HumanMessage(ANSWER_USER_PROMPT.format(
                item_names="、".join(item_names),
                chat_history=state.get("chat_history", "暂无历史对话"),
                references=references,
                question=state["resolved_question"],
            )),
        ]):
            text = chunk.text
            if text:
                answer_parts.append(text)
                report_answer_delta(text)
    except Exception as error:
        raise LLMError(f"生成答案失败: {error}", node_name="generate_answer") from error

    return _render_images("".join(answer_parts), images)


def _save_chat_messages(answer: str, answer_type: AnswerType, state: QueryState) -> None:
    user_id = state.get("user_id")
    session_id = state.get("session_id")
    task_id = state.get("task_id")
    if user_id is not None and session_id is not None and task_id is not None:
        get_chat_history_store().save_turn(
            session_id, task_id, state["question"], answer, user_id=user_id, answer_type=answer_type,
        )


def _build_references(chunks: list[Document]) -> tuple[str, dict[str, str]]:
    images: dict[str, str] = {}
    image_refs_by_url: dict[str, str] = {}

    def replace_image(match: re.Match[str]) -> str:
        if match["html"] is None:
            caption = match["caption"].strip()
            url = match["target"].strip()
        else:
            attrs = html_image_attributes(match["html"])
            caption = escape_markdown_alt(" ".join((attrs.get("alt") or "").split()))
            url = (attrs.get("src") or "").strip()

        if not caption or not url:
            return ""
        if url.casefold().startswith("data:image/"):
            return caption

        reference = image_refs_by_url.setdefault(url, f"[[IMAGE_{len(images) + 1}]]")
        images.setdefault(reference, f"![{caption}]({url})")
        return f"{reference} 图片说明 {caption}"

    references = []
    for chunk in chunks:
        item_name = chunk.metadata.get("item_name", "")
        section_path = chunk.metadata.get("section_path", "")
        content = _REFERENCE_IMAGE_RE.sub(replace_image, chunk.page_content)
        references.append(f"商品 {item_name}\n章节 {section_path}\n{content}")

    return "\n\n".join(references), images


def _render_images(answer: str, images: dict[str, str]) -> str:
    answer = _MARKDOWN_IMAGE_RE.sub(lambda match: match["caption"], answer)
    return _IMAGE_REFERENCE_RE.sub(lambda match: images.pop(match[0], ""), answer).strip()
