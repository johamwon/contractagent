"""文本处理纯工具(仅标准库,便于独立单元测试)。"""
from __future__ import annotations


def sample_head_mid_tail(text: str, budget: int,
                         head_ratio: float = 0.6, mid_ratio: float = 0.2) -> str:
    """长文本三段采样:头 / 中 / 尾,总长约 budget 字符。
    短于 budget 原样返回。相比「仅取首尾」,保留中段以避免长合同
    丢失中部关键条款(如分期付款计划、违约责任、质保约定)。
    """
    n = len(text)
    if n <= budget:
        return text
    head_len = int(budget * head_ratio)
    mid_len = int(budget * mid_ratio)
    tail_len = budget - head_len - mid_len
    head = text[:head_len]
    mid_start = max(head_len, (n - mid_len) // 2)
    mid = text[mid_start: mid_start + mid_len]
    tail = text[-tail_len:] if tail_len > 0 else ""
    return f"{head}\n……（中段节选）……\n{mid}\n……（中间内容略）……\n{tail}"
