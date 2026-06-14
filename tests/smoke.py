"""冒烟测试：导入全部模块、建库、起 FastAPI、探测重型依赖。不下载大模型。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def check_imports():
    print("== 重型依赖导入 ==")
    mods = ["llama_cpp", "fastembed", "paddleocr", "fitz", "docx", "lancedb",
            "apscheduler", "httpx", "pdfplumber"]
    for m in mods:
        try:
            mod = __import__(m)
            ver = getattr(mod, "__version__", "?")
            print(f"  ok  {m:14s} {ver}")
        except Exception as e:  # noqa: BLE001
            print(f"  XX  {m:14s} {type(e).__name__}: {e}")


def check_app():
    print("== FastAPI + DB ==")
    from fastapi.testclient import TestClient
    from backend.main import app
    with TestClient(app) as client:
        r = client.get("/api/system")
        print("  /api/system:", r.status_code, r.json().get("model_label"))
        r = client.get("/api/contracts")
        print("  /api/contracts:", r.status_code, "count=", len(r.json()))
        r = client.get("/api/reminders/dashboard")
        print("  /api/reminders/dashboard:", r.status_code)
        r = client.get("/")
        print("  / (index.html):", r.status_code)


def check_units():
    print("== 关键纯逻辑单元 ==")
    from backend.parsing.extract import detect_file_type
    from backend.index.chunk import chunk_text
    from backend.reminder.nodes import parse_date
    from backend.reminder.channels import _dingtalk_sign, _feishu_sign
    assert detect_file_type("a.pdf") == "pdf"
    assert detect_file_type("a.docx") == "docx"
    assert detect_file_type("a.png") == "image"
    assert parse_date("2026年7月1日") == "2026-07-01"
    assert parse_date("2026/07/01") == "2026-07-01"
    ft = "===== 第 1 页 =====\n" + ("合同内容很长。" * 200)
    chunks = chunk_text(ft)
    assert chunks and all(c["page"] == 1 for c in chunks)
    _dingtalk_sign("x"); _feishu_sign("y")
    print(f"  ok  分块={len(chunks)}，日期解析/加签/类型识别 全部通过")


if __name__ == "__main__":
    check_imports()
    check_units()
    check_app()
    print("\nSMOKE OK")
