from collections import defaultdict

from langchain_core.documents import Document

import core.config as config
from core.exceptions import ConfigurationError, RerankError
from graphs.query.events import report_query_progress
from graphs.query.state import QueryState
from infrastructure.models.rerank import score_pairs


def rerank_chunks(state: QueryState) -> dict[str, list[Document]]:
    """重排序"""
    report_query_progress("running", "正在重排检索结果")
    min_chunks = config.RERANK_MIN_CHUNKS
    max_chunks = config.RERANK_MAX_CHUNKS
    score_gap = config.RERANK_SCORE_GAP
    if not 1 <= min_chunks <= max_chunks:
        raise ConfigurationError("重排保留数必须满足 1 <= 最小值 <= 最大值", node_name="rerank_chunks")
    if not 0 < score_gap <= 1:
        raise ConfigurationError("重排分差阈值必须大于 0 且不超过 1", node_name="rerank_chunks")

    question = state["resolved_question"]
    chunks = state["rrf_chunks"]
    ranked_by_item: defaultdict[str | None, list[tuple[Document, float]]] = defaultdict(list)
    try:
        scores = score_pairs([(question, chunk.page_content) for chunk in chunks])
        for chunk, score in zip(chunks, scores, strict=True):
            ranked_by_item[chunk.metadata.get("item_name")].append((chunk, score))
    except Exception as error:
        raise RerankError(f"文档块重排失败: {error}", node_name="rerank_chunks") from error

    selected = []
    for ranked in ranked_by_item.values():
        ranked.sort(key=lambda result: result[1], reverse=True)
        keep = min(max_chunks, len(ranked))
        for index in range(1, keep):
            if ranked[index - 1][1] - ranked[index][1] >= score_gap:
                keep = max(index, min(min_chunks, keep))
                break
        selected.extend(ranked[:keep])

    selected.sort(key=lambda result: result[1], reverse=True)
    reranked_chunks = [
        chunk.model_copy(update={"metadata": {**chunk.metadata, "rerank_score": score}})
        for chunk, score in selected
    ]
    return {"reranked_chunks": reranked_chunks}
