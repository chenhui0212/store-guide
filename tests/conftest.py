from contextlib import ExitStack
from functools import partial
from pathlib import Path
from uuid import uuid4

import pytest

import core.config as config
from tests.helpers.chunk_io import load_chunks


@pytest.fixture(scope="session")
def fixtures_dir() -> Path:
    return Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def la2608_pdf(fixtures_dir) -> Path:
    return fixtures_dir / "documents" / "H3C LA2608室内无线网关 用户手册.pdf"


@pytest.fixture(scope="session")
def rs12_pdf(fixtures_dir) -> Path:
    return fixtures_dir / "documents" / "万用表RS-12的使用.pdf"


@pytest.fixture
def rs12_chunks(fixtures_dir, rs12_pdf):
    # 节点会修改 metadata，每个用例都从固定样本读取一份。
    return load_chunks(fixtures_dir / "chunks" / f"{rs12_pdf.stem}_chunks.jsonl")


@pytest.fixture
def rs12_document(rs12_pdf, rs12_chunks):
    item_name = "RS-12 数字万用表"
    for chunk in rs12_chunks:
        chunk.metadata["item_name"] = item_name
    return {
        "file_path": str(rs12_pdf),
        "file_title": rs12_pdf.stem,
        "item_name": item_name,
        "chunks": rs12_chunks,
    }


@pytest.fixture
def milvus_client(monkeypatch):
    """每个用例使用独立的临时集合，即使建表中途失败也清理。"""
    from infrastructure.storage import milvus_embedding_store as store

    prefix = f"test_{uuid4().hex}"
    items, chunks = f"{prefix}_items", f"{prefix}_chunks"
    monkeypatch.setattr(config, "MILVUS_ITEM_NAME_COLLECTION", items)
    monkeypatch.setattr(config, "MILVUS_CHUNK_COLLECTION", chunks)

    with ExitStack() as cleanup:
        client = store._connect_to_database()
        cleanup.callback(client.close)
        cleanup.callback(client.drop_collection, items)
        cleanup.callback(client.drop_collection, chunks)
        store.get_embedding_store_client.cache_clear()
        cleanup.callback(store.get_embedding_store_client.cache_clear)
        monkeypatch.setattr(store, "_connect_to_database", lambda: client)
        # 测试写入后立即检索，避免依赖后台同步时间。
        create_collection = partial(client.create_collection, consistency_level="Strong")
        monkeypatch.setattr(client, "create_collection", create_collection)
        yield client


@pytest.fixture
def indexed_rs12_name(milvus_client, rs12_document) -> str:
    """查询用例自行准备检索数据，无需先执行导入测试。"""
    from graphs.ingestion.nodes.embed_document import embed_document
    from graphs.ingestion.nodes.store_embeddings import store_embeddings

    store_embeddings({**rs12_document, **embed_document(rs12_document)})
    return rs12_document["item_name"]


@pytest.fixture
def image_bucket(monkeypatch):
    """仅清理由当前用例创建的 MinIO 桶及图片。"""
    from infrastructure.storage.minio_image_store import get_image_store_client

    bucket = f"test-{uuid4().hex}"
    monkeypatch.setattr(config, "MINIO_BUCKET", bucket)
    get_image_store_client.cache_clear()
    client = get_image_store_client()._client
    try:
        yield bucket
    finally:
        get_image_store_client.cache_clear()
        for obj in client.list_objects(bucket, recursive=True):
            client.remove_object(bucket, obj.object_name)
        client.remove_bucket(bucket)
