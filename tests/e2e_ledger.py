"""存量管理端到端：文件夹导入 -> 后台抽取 -> 台账透视 -> 导出 xlsx。"""
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402
from tests.e2e_index import make_sample_docx  # noqa: E402
from backend.main import app  # noqa: E402


def main():
    folder = Path(tempfile.mkdtemp())
    make_sample_docx(folder / "租赁合同样例.docx")
    print("导入文件夹:", folder)

    with TestClient(app) as c:
        r = c.post("/api/contracts/import_folder", json={"path": str(folder)})
        print("import_folder:", r.status_code, r.json())

        cid = None
        for _ in range(120):
            rows = c.get("/api/contracts/ledger").json()
            if rows:
                cid = rows[0]["id"]
                if rows[0]["status"] in ("ready", "error"):
                    break
            time.sleep(2)

        rows = c.get("/api/contracts/ledger").json()
        print(f"台账行数: {len(rows)}")
        ok_fields = False
        if rows:
            r0 = rows[0]
            print(f"  名称={r0.get('title')}  甲方={r0.get('party_a')}  乙方={r0.get('party_b')}")
            print(f"  到期={r0.get('expiry_date')}  金额={r0.get('amount')}  状态={r0.get('status')}")
            ok_fields = bool(r0.get("party_a") and r0.get("expiry_date"))

        x = c.get("/api/contracts/export?fmt=xlsx")
        print(f"导出 xlsx: {x.status_code}, {len(x.content)} bytes, magic={x.content[:2] == b'PK'}")
        cv = c.get("/api/contracts/export?fmt=csv")
        print(f"导出 csv: {cv.status_code}, BOM={cv.content[:3] == b'\xef\xbb\xbf'}")

        if cid:
            c.delete(f"/api/contracts/{cid}")

    shutil.rmtree(folder, ignore_errors=True)
    print("LEDGER E2E OK" if ok_fields else "LEDGER E2E：导入成功但字段偏少")


if __name__ == "__main__":
    main()
