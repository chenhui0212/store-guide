from collections.abc import Callable
from functools import cache, wraps
from threading import Lock
from typing import TypeVar

T = TypeVar("T")


def cached_model(factory: Callable[[], T]) -> Callable[[], T]:
    """并发首次访问时只创建一个实例，推理在锁外执行。"""
    lock = Lock()
    load = cache(factory)

    @wraps(factory)
    def get_model() -> T:
        with lock:
            return load()

    return get_model
