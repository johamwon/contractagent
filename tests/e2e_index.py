"""端到端（不含 LLM）：生成样例合同 -> 解析 -> 向量索引 -> 语义检索。
验证 PyMuPDF/docx 解析、fastembed 向量化、LanceDB 检索整条链路。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.parsing.extract import parse_document  # noqa: E402

SAMPLE = """房屋租赁合同

甲方（出租方）：北京示例科技有限公司
乙方（承租方）：上海测试贸易有限公司

签订日期：2026年1月15日
本合同自2026年2月1日起生效，租赁期限至2027年1月31日止。

第一条 租金与付款方式
月租金为人民币壹万元整（￥10,000）。乙方应于每月5日前支付当月租金，
逾期付款每日按租金千分之三支付违约金。

第二条 甲方核心履约义务
甲方应保证房屋符合安全使用条件，并负责房屋主体结构的维修。

第三条 乙方核心履约义务
乙方应按时支付租金，不得擅自改变房屋用途，不得转租。

第四条 违约责任
任何一方违约，应赔偿对方因此遭受的损失。
"""


def make_sample_docx(path: Path) -> None:
    import docx
    d = docx.Document()
    for line in SAMPLE.splitlines():
        d.add_paragraph(line)
    d.save(str(path))


def main():
    tmp = Path(__file__).resolve().parent / "_sample_contract.docx"
    make_sample_docx(tmp)
    print("生成样例:", tmp.name)

    parsed = parse_document(tmp)
    print(f"解析: file_type={parsed.file_type} pages={parsed.page_count} chars={len(parsed.full_text)} ocr={parsed.used_ocr}")
    assert "租金" in parsed.full_text

    from backend.index.vector import index_contract, search, delete_contract
    cid = "test_e2e_contract"
    delete_contract(cid)
    n = index_contract(cid, parsed.full_text)
    print(f"索引: 写入 {n} 块")
    assert n > 0

    for q in ["每月几号付租金？", "违约金怎么算", "乙方的义务是什么"]:
        hits = search(q, contract_id=cid, k=2)
        top = hits[0]["text"][:50].replace("\n", " ") if hits else "(无)"
        print(f"  Q: {q}\n     -> 命中{len(hits)}条, top: {top}…")
        assert hits

    delete_contract(cid)
    tmp.unlink(missing_ok=True)
    print("\nE2E INDEX OK")


if __name__ == "__main__":
    main()
