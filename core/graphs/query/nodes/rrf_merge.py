from collections import defaultdict

from langchain_core.documents import Document

import core.config as config
from core.graphs.query.state import QueryState


def rrf_merge(state: QueryState) -> dict[str, list[Document]]:
    """排序融合文档块"""
    rank_constant = config.RRF_K
    sources = (
        (state.get("retrieved_chunks", []), config.RRF_HYBRID_WEIGHT),
        (state.get("hyde_chunks", []), config.RRF_HYDE_WEIGHT),
    )

    # 排序融合
    chunks_by_id: dict[str, Document] = {}
    scores: defaultdict[str, float] = defaultdict(float)
    for chunks, weight in sources:
        item_ranks: defaultdict[str | None, int] = defaultdict(int)
        for chunk in chunks:
            chunk_id = chunk.id
            item_name = chunk.metadata.get("item_name")
            item_ranks[item_name] += 1
            scores[chunk_id] += weight / (rank_constant + item_ranks[item_name])
            chunks_by_id.setdefault(chunk_id, chunk)

    # 按商品保留
    selected_per_item: defaultdict[str | None, int] = defaultdict(int)
    ranked_chunks = []
    for chunk_id in sorted(scores, key=scores.__getitem__, reverse=True):
        chunk = chunks_by_id[chunk_id]
        item_name = chunk.metadata.get("item_name")
        if selected_per_item[item_name] >= config.CHUNK_SEARCH_LIMIT:
            continue

        metadata = {**chunk.metadata, "rrf_score": scores[chunk_id]}
        ranked_chunks.append(chunk.model_copy(update={"metadata": metadata}))
        selected_per_item[item_name] += 1

    return {"rrf_chunks": ranked_chunks}
