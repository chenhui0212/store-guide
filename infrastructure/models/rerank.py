from __future__ import annotations

from os.path import expanduser
from threading import Lock
from typing import TYPE_CHECKING

import core.config as config
from infrastructure.models import cached_model

if TYPE_CHECKING:
    from FlagEmbedding import FlagReranker

_score_lock = Lock()


@cached_model
def get_reranker() -> FlagReranker:
    from FlagEmbedding import FlagReranker

    return FlagReranker(
        expanduser(config.RERANK_MODEL),
        devices=config.RERANK_DEVICE,
        batch_size=config.RERANK_BATCH_SIZE,
        use_fp16=config.RERANK_USE_FP16,
    )


def score_pairs(pairs: list[tuple[str, str]]) -> list[float]:
    """将问题与正文配对，返回归一化后的相关度分数"""
    model = get_reranker()
    with _score_lock:
        return model.compute_score(pairs, normalize=True)
