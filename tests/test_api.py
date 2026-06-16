"""API 集成测试（FastAPI TestClient）。需安装 fastapi/numpy/httpx/apscheduler/
python-multipart/pydantic-settings(+cryptography)。不触发重型模型（llama/lancedb/
paddle/fastembed），仅验证路由、认证中间件放行、渠道加密落库与脱敏返回。"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import backend.store.db as db

_tmp = Path(tempfile.gettempdir()) / "ca_test_api.db"
for ext in ("", "-wal", "-shm"):
    p = Path(str(_tmp) + ext)
    if p.exists():
        p.unlink()
db.DB_PATH = _tmp

from fastapi.testclient import TestClient

from backend.main import app


def run():
    with TestClient(app) as client:
        assert client.get("/api/system").status_code == 200
        assert client.get("/api/contracts").json() == []
        assert client.get("/api/reminders/dashboard").status_code == 200
        assert client.get("/api/reminders/pending").json() == []
        assert client.get("/").status_code == 200

        # 新增渠道
        r = client.post("/api/channels", json={
            "type": "dingtalk", "name": "法务群",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=XYZ",
            "secret": "S3CR3T"})
        assert r.status_code == 200, r.text

        # 列表应脱敏:不回传明文 webhook_url,只给掩码与 has_secret
        chans = client.get("/api/channels").json()
        assert chans and "webhook_url" not in chans[0]
        assert chans[0]["has_secret"] is True
        assert chans[0]["webhook_url_masked"].startswith("https://")

        # 直接查库:webhook_url 应已加密落库（cryptography 可用时带 enc:v1: 前缀）
        with db.get_conn() as c:
            raw = c.execute("SELECT webhook_url FROM channels").fetchone()[0]
        assert raw.startswith("enc:v1:"), f"未加密落库: {raw[:32]}"

        assert client.get("/api/contracts/nonexistent").status_code == 404
    print("test_api OK")


if __name__ == "__main__":
    run()
