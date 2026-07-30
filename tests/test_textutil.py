"""textutil 纯逻辑单元测试(仅标准库,可直接 `python tests/test_textutil.py` 运行)。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.textutil import sample_head_mid_tail


def test_short_passthrough():
    assert sample_head_mid_tail("短文本", 5000) == "短文本"
    assert sample_head_mid_tail("x" * 5000, 5000) == "x" * 5000   # 等于预算也原样


def test_long_sampling():
    text = ("H" * 10000) + ("M" * 10000) + ("T" * 10000)   # 头/中/尾可区分
    out = sample_head_mid_tail(text, 5000)
    assert "……（中段节选）……" in out
    assert "……（中间内容略）……" in out
    assert out.startswith("H")          # 头取自开头
    assert out.rstrip().endswith("T")   # 尾取自结尾
    assert "M" in out                   # 含中段(关键:旧实现会丢失)
    assert len(out) < 5000 + 60         # 预算大致守恒


if __name__ == "__main__":
    test_short_passthrough()
    test_long_sampling()
    print("test_textutil OK")
