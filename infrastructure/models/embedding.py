from pymilvus.model.hybrid import BGEM3EmbeddingFunction

import core.config as config

embed_func = BGEM3EmbeddingFunction(
    model_name=config.EMBEDDING_MODEL,
    batch_size=config.EMBEDDING_BATCH_SIZE,
    device=config.EMBEDDING_DEVICE,
    use_fp16=config.EMBEDDING_USE_FP16,
)


def encode_embedding_query(text: str) -> tuple[list[float], dict[int, float]]:
    vectors = embed_func.encode_queries([text])
    dense_vector = vectors["dense"][0].tolist()
    sparse_row = vectors["sparse"].tocsr()
    sparse_vector = dict(zip(sparse_row.indices.tolist(), sparse_row.data.tolist(), strict=True))
    return dense_vector, sparse_vector
