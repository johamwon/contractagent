"""
文件路径安全工具(纯标准库,便于独立单元测试)。
用于「导入文件夹」等接收用户本机路径的场景:规范化 + 基本护栏。
"""
from __future__ import annotations

from pathlib import Path


def resolve_dir(raw: str) -> Path:
    """规范化用户输入的目录路径并做基本护栏:
    - 去首尾空白与成对引号、展开 ~、resolve() 规范化(消解 .. 与符号链接)
    - 拒绝空路径
    - 拒绝盘符 / 文件系统根(避免递归扫描整盘)
    返回规范化后的 Path;不合法抛 ValueError。
    注意:本函数**不**检查目录是否存在,存在性由调用方判断(便于区分错误提示)。
    """
    s = (raw or "").strip().strip('"').strip("'").strip()
    if not s:
        raise ValueError("请输入文件夹路径")
    try:
        p = Path(s).expanduser().resolve()
    except (OSError, RuntimeError) as e:
        raise ValueError(f"无效路径:{e}")
    if p.parent == p:   # 盘符根(C:\)或文件系统根(/)
        raise ValueError("请勿选择盘符根目录,请指定更具体的合同文件夹")
    return p
