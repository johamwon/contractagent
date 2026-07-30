"""jobs 队列单元测试(仅标准库,可直接 `python tests/test_jobs.py` 运行)。"""
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import jobs


def test_serial_execution():
    results = []
    lock = threading.Lock()

    def work(i):
        with lock:
            results.append(i)

    for i in range(20):
        jobs.submit(work, i)
    jobs._q.join()                       # 等队列全部 task_done
    assert sorted(results) == list(range(20)), results


if __name__ == "__main__":
    test_serial_execution()
    print("test_jobs OK")
