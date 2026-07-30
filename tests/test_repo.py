"""repo CRUD 测试（临时 DB，不污染真实数据）。需 pydantic-settings(+可选 cryptography)。"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import backend.store.db as db

_tmp = Path(tempfile.gettempdir()) / "ca_test_repo.db"
for ext in ("", "-wal", "-shm"):
    p = Path(str(_tmp) + ext)
    if p.exists():
        p.unlink()
db.DB_PATH = _tmp           # 切到临时库后再建表
db.init_db()

from backend.store import repo


def test_contract_and_fields():
    cid = repo.create_contract("a.pdf", "/x/a.pdf", "pdf")
    assert repo.get_contract(cid)["original_filename"] == "a.pdf"
    repo.update_contract(cid, status="ready", title="租赁合同")
    c = repo.get_contract(cid)
    assert c["status"] == "ready" and c["title"] == "租赁合同"
    repo.replace_fields(cid, [{"field_key": "party_a", "field_value": "甲公司"}])
    assert any(f["field_key"] == "party_a" and f["field_value"] == "甲公司"
               for f in repo.get_fields(cid))


def test_update_rejects_bad_column():
    cid = repo.create_contract("b.pdf", "/x/b.pdf", "pdf")
    try:
        repo.update_contract(cid, **{"evil; DROP": "x"})
        raise AssertionError("应拒绝非法列名")
    except ValueError:
        pass


def test_channel_roundtrip():
    chid = repo.add_channel("dingtalk", "法务群", "https://hook/abc", "secret123")
    ch = repo.get_channel(chid)
    assert ch["webhook_url"] == "https://hook/abc"   # 读出应已解密
    assert ch["secret"] == "secret123"
    repo.update_channel(chid, webhook_url="https://hook/xyz")
    assert repo.get_channel(chid)["webhook_url"] == "https://hook/xyz"


def test_nodes_confirm():
    cid = repo.create_contract("c.pdf", "/x/c.pdf", "pdf")
    nid = repo.add_node(cid, "expiry", "到期日", "2026-12-31", review_status="pending")
    repo.confirm_node(nid)
    assert repo.get_nodes_for_contract(cid)[0]["review_status"] == "confirmed"


if __name__ == "__main__":
    test_contract_and_fields()
    test_update_rejects_bad_column()
    test_channel_roundtrip()
    test_nodes_confirm()
    print("test_repo OK")
