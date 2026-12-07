import re

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage

from core.exceptions import LLMError
from core.graphs.query.state import QueryState
from infrastructure.models.chat import chat_llm
from prompts.query_prompts import ANSWER_SYSTEM_PROMPT, ANSWER_USER_PROMPT

_NO_ITEM_ANSWER = "抱歉，没有找到相关商品。请提供更完整的商品名称或型号。"
_MARKDOWN_IMAGE_RE = re.compile(
    r"!\[(?P<caption>(?:\\.|[^]\\\r\n])*)]\([ \t]*"
    r"(?P<target><[^<>\r\n]+>|[^()\s]+)[ \t]*\)"
)
_IMAGE_REFERENCE_RE = re.compile(r"\[\[IMAGE_\d+]]")


def generate_answer(state: QueryState) -> dict[str, str]:
    """生成答案"""
    matches = state["item_matches"]
    if not any(match["confirmed"] or match["options"] for match in matches):
        return {"answer": _NO_ITEM_ANSWER}

    item_names = [match["confirmed"] for match in matches]
    references, images = _build_references(state["reranked_chunks"])
    try:
        result = chat_llm.invoke([
            SystemMessage(ANSWER_SYSTEM_PROMPT),
            HumanMessage(ANSWER_USER_PROMPT.format(
                item_names="、".join(item_names),
                chat_history="暂无历史对话",
                references=references,
                question=state["question"],
            )),
        ])
    except Exception as error:
        raise LLMError(f"生成答案失败: {error}", node_name="generate_answer") from error

    answer = _render_images(result.text, images)
    return {"answer": answer}


def _build_references(chunks: list[Document]) -> tuple[str, dict[str, str]]:
    images: dict[str, str] = {}
    image_refs_by_url: dict[str, str] = {}

    def replace_image(match: re.Match[str]) -> str:
        caption = match["caption"].strip()
        url = match["target"].strip()
        if not caption:
            return ""

        reference = image_refs_by_url.setdefault(url, f"[[IMAGE_{len(images) + 1}]]")
        images.setdefault(reference, f"![{caption}]({url})")
        return f"{reference} 图片说明 {caption}"

    references = []
    for chunk in chunks:
        item_name = chunk.metadata.get("item_name", "")
        section_path = chunk.metadata.get("section_path", "")
        content = _MARKDOWN_IMAGE_RE.sub(replace_image, chunk.page_content)
        references.append(f"商品 {item_name}\n章节 {section_path}\n{content}")

    return "\n\n".join(references), images


def _render_images(answer: str, images: dict[str, str]) -> str:
    answer = _MARKDOWN_IMAGE_RE.sub(lambda match: match["caption"], answer)
    return _IMAGE_REFERENCE_RE.sub(lambda match: images.pop(match[0], ""), answer).strip()
