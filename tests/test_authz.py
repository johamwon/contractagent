"""authz 纯逻辑单元测试(仅标准库,可直接 `python tests/test_authz.py` 运行)。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.authz import is_authorized


def test_localhost_always_ok():
    assert is_authorized("127.0.0.1", "", None)
    assert is_authorized("::1", "secret", None)
    assert is_authorized("localhost", "", "anything")
    assert is_authorized("testclient", "", None)   # 测试客户端放行


def test_external_requires_token():
    assert not is_authorized("192.168.1.5", "", None)        # 未配置 token → 拒绝外部
    assert not is_authorized("192.168.1.5", "secret", None)
    assert not is_authorized("192.168.1.5", "secret", "wrong")
    assert is_authorized("192.168.1.5", "secret", "secret")  # 匹配 → 放行


if __name__ == "__main__":
    test_localhost_always_ok()
    test_external_requires_token()
    print("test_authz OK")
