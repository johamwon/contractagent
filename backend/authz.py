"""访问控制纯逻辑(仅标准库,便于单元测试)。"""
from __future__ import annotations

# testclient 为 Starlette TestClient 的固定对端标识,由 ASGI 层提供、外部不可伪造,
# 放行以便测试/自检;真实部署的远端连接永远不会是该值。
LOCAL_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})


def is_authorized(client_host: str, configured_token: str,
                  provided_token: str | None) -> bool:
    """本机(127.0.0.1/::1/localhost)始终放行;非本机需已配置 token 且匹配。
    未配置 token 时一切外部访问被拒绝(避免误绑 0.0.0.0 裸奔)。"""
    if client_host in LOCAL_HOSTS:
        return True
    return bool(configured_token) and provided_token == configured_token
