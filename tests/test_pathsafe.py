"""pathsafe 纯逻辑单元测试(仅标准库,可直接 `python tests/test_pathsafe.py` 运行)。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.pathsafe import resolve_dir


def test_reject_empty():
    for bad in ["", "   ", '""', "''"]:
        try:
            resolve_dir(bad)
            raise AssertionError(f"应拒绝空路径: {bad!r}")
        except ValueError:
            pass


def test_reject_root():
    root = Path.cwd().anchor   # 当前盘符根:Windows 'C:\\'、POSIX '/'
    try:
        resolve_dir(root)
        raise AssertionError("应拒绝盘符根目录")
    except ValueError:
        pass


def test_normalize_quotes_and_resolve():
    here = Path(__file__).resolve().parent
    got = resolve_dir(f'"{here}"')   # 带引号也应正确解析
    assert got == here
    assert got.parent != got         # 非根


if __name__ == "__main__":
    test_reject_empty()
    test_reject_root()
    test_normalize_quotes_and_resolve()
    print("test_pathsafe OK")
