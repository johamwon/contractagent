"""端到端（含 LLM）：样例合同 -> 解析 -> llama.cpp 抽取字段 -> 派生节点。
需先下载 GGUF 模型。这是 CPU 推理，耗时数十秒属正常。"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.llm.engine import engine_ready  # noqa: E402
from backend.parsing.extract import parse_document  # noqa: E402
from tests.e2e_index import SAMPLE, make_sample_docx  # noqa: E402


def main():
    if not engine_ready():
        print("模型未下载，先运行：python scripts/download_model.py --tier 3b")
        sys.exit(2)

    tmp = Path(__file__).resolve().parent / "_sample_llm.docx"
    make_sample_docx(tmp)
    parsed = parse_document(tmp)
    print(f"解析完成：{parsed.page_count} 页, {len(parsed.full_text)} 字\n")

    from backend.llm.extract import FIELD_LABELS, extract_fields
    t0 = time.time()
    print("LLM 抽取中（CPU，请稍候）…")
    fields = extract_fields(parsed.full_text)
    dt = time.time() - t0

    print(f"\n==== 抽取结果（{dt:.1f}s）====")
    for f in fields:
        label = FIELD_LABELS.get(f["field_key"], f["field_key"])
        val = f["field_value"] or "—"
        loc = f"P{f['source_page']}" if f.get("source_page") else "?"
        located = "✓定位" if f.get("char_start") is not None else "未定位"
        print(f"  {label:14s}: {val}   [{loc} {located}]")

    from backend.reminder.nodes import derive_nodes, parse_date
    print("\n==== 派生节点 ====")
    by = {f["field_key"]: f["field_value"] for f in fields}
    for k in ("effective_date", "expiry_date"):
        print(f"  {k}: {by.get(k)} -> {parse_date(by.get(k))}")

    tmp.unlink(missing_ok=True)
    # 基本校验：至少抽到甲乙方或日期之一
    got = sum(1 for f in fields if f["field_value"])
    print(f"\n非空字段数：{got}/{len(fields)}")
    print("E2E LLM OK" if got >= 3 else "E2E LLM 抽取偏少（可能受小模型/截断影响）")


if __name__ == "__main__":
    main()
