"""crypto 加解密往返测试。需安装 cryptography + pydantic-settings 后运行。
未装 cryptography 时为明文降级，round-trip 仍应成立。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.crypto import decrypt_field, encrypt_field


def test_roundtrip():
    for s in ["https://oapi.dingtalk.com/robot/send?access_token=abc", "密钥SECRET", ""]:
        assert decrypt_field(encrypt_field(s)) == s


def test_plaintext_compat():
    assert decrypt_field("plain-old-url") == "plain-old-url"   # 旧明文无前缀,原样返回
    assert decrypt_field(None) is None


if __name__ == "__main__":
    test_roundtrip()
    test_plaintext_compat()
    print("test_crypto OK")
