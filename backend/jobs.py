"""
入库任务队列:单后台 worker 线程串行执行。
CPU 密集任务(解析 / OCR / LLM 抽取)串行最稳、内存可控；替代 FastAPI
BackgroundTasks 的「每任务一线程」并发，避免批量/文件夹导入时多个推理
争抢 CPU 与内存导致卡顿或 OOM。
"""
from __future__ import annotations

import logging
import queue
import threading
from typing import Callable

log = logging.getLogger(__name__)

_q: "queue.Queue" = queue.Queue()
_worker: threading.Thread | None = None
_lock = threading.Lock()


def _run() -> None:
    while True:
        job = _q.get()
        try:
            if job is None:        # 哨兵:优雅退出
                return
            fn, args = job
            try:
                fn(*args)
            except Exception:  # noqa: BLE001
                log.exception("入库任务执行失败")
        finally:
            _q.task_done()


def start_worker() -> None:
    global _worker
    with _lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_run, name="ingest-worker", daemon=True)
            _worker.start()
            log.info("入库 worker 已启动")


def submit(fn: Callable, *args) -> None:
    """提交一个后台任务(单 worker 串行执行)。"""
    start_worker()
    _q.put((fn, args))


def stop_worker() -> None:
    """优雅停止 worker(进程退出时 daemon 线程也会自动结束)。"""
    global _worker
    with _lock:
        if _worker is not None and _worker.is_alive():
            _q.put(None)
            _worker = None


def queue_size() -> int:
    return _q.qsize()
