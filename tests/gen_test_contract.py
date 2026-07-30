"""生成一份测试合同 docx，用于端到端验证（字段/节点/审查/问答都有料可抽）。"""
import sys
from pathlib import Path

from docx import Document

doc = Document()
doc.add_heading("技术服务合同", 0)
doc.add_paragraph("合同编号：HT-2026-0315")
doc.add_paragraph("甲方（委托方）：北京示例科技有限公司")
doc.add_paragraph("乙方（服务方）：上海样板信息技术有限公司")
doc.add_paragraph("签订日期：2026年3月15日")
doc.add_paragraph("第一条 服务内容：乙方为甲方提供企业管理软件的开发与维护服务。")
doc.add_paragraph("第二条 合同金额：本合同总金额为人民币伍拾万元整（¥500,000.00）。")
doc.add_paragraph("第三条 付款方式：分两期支付。首期款项为合同金额的50%，于本合同签订后10日内支付；"
                  "尾款为合同金额的50%，于项目验收合格后30日内支付。")
doc.add_paragraph("第四条 合同期限：本合同自2026年4月1日起生效，至2026年7月1日终止。")
doc.add_paragraph("第五条 验收：乙方应于2026年6月20日前完成开发并交付甲方验收。")
doc.add_paragraph("第六条 质保：乙方对交付成果提供自验收之日起12个月的质量保证。")
doc.add_paragraph("第七条 甲方义务：甲方应按约定及时支付款项，并提供必要的业务资料与配合。")
doc.add_paragraph("第八条 乙方义务：乙方应按约定时间、质量完成开发，并对甲方商业信息保密。")
doc.add_paragraph("第九条 违约责任：任何一方违约，应向守约方支付合同总金额10%的违约金。")
doc.add_paragraph("第十条 争议解决：因本合同引起的争议，双方协商解决；协商不成的，提交甲方所在地人民法院诉讼。")

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"E:\contractagent\data\测试-技术服务合同.docx")
out.parent.mkdir(parents=True, exist_ok=True)
doc.save(str(out))
print("saved:", out)
