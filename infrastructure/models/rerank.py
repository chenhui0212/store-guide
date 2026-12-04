from functools import lru_cache
from os.path import expanduser
from threading import Lock

from FlagEmbedding import FlagReranker

import core.config as config

_model_lock = Lock()


@lru_cache(maxsize=1)
def _get_reranker() -> FlagReranker:
    return FlagReranker(
        expanduser(config.RERANK_MODEL),
        devices=config.RERANK_DEVICE,
        batch_size=config.RERANK_BATCH_SIZE,
        use_fp16=config.RERANK_USE_FP16,
    )


def score_pairs(pairs: list[tuple[str, str]]) -> list[float]:
    """将问题与正文配对，返回归一化后的相关度分数"""
    with _model_lock:
        return _get_reranker().compute_score(pairs, normalize=True)
