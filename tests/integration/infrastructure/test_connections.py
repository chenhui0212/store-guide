"""基础设施连接冒烟测试。"""
import os

import pytest

import core.config as config


def test_milvus():
    from pymilvus import MilvusClient

    client = MilvusClient(uri=config.MILVUS_URI)
    try:
        assert client.get_server_version(), "Milvus 未返回版本号"
    finally:
        client.close()


@pytest.mark.skipif(not os.getenv("NEO4J_URI"), reason="未配置可选的 Neo4j 服务")
def test_neo4j():
    from neo4j import GraphDatabase

    auth = (config.NEO4J_USERNAME, config.NEO4J_PASSWORD)
    with GraphDatabase.driver(config.NEO4J_URI, auth=auth) as driver:
        driver.verify_connectivity()
        with driver.session() as session:
            record = session.run("RETURN 1 AS num").single()
    assert record and record["num"] == 1


def test_postgres():
    from psycopg import connect

    with connect(config.POSTGRES_URI, connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            assert cur.fetchone() == (1,)


def test_minio():
    from minio import Minio

    client = Minio(
        config.MINIO_ENDPOINT,
        access_key=config.MINIO_ACCESS_KEY,
        secret_key=config.MINIO_SECRET_KEY,
        secure=config.MINIO_SECURE,
    )
    assert isinstance(client.list_buckets(), list), "MinIO 未返回存储桶列表"
