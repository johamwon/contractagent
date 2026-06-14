# 合同管理 Agent（纯本地 · CPU）

个人电脑上运行的合同管理助手，由机器人小助手「**小契**」陪你打理合同：上传合同自动解析与 OCR、
用本地大模型抽取关键字段与核心事件、语义检索与 AI 问答、条款风险审查、合同重要节点到期提醒并
推送到**钉钉 / 飞书 / 企业微信**。处理时小契会实时播报进度（解析/OCR第N页/抽取/审查）。

> **隐私**：合同正文与文件**绝不出本机**。唯一的出站网络是「提醒推送」到 IM 群，
> 且默认只发「合同名 + 节点 + 日期 + 剩余天数」，金额/对方等敏感字段默认不外发（可在设置里开）。
> 模型首次下载走 HF 镜像。

---

## 技术栈

| 模块 | 选型 |
|---|---|
| LLM 推理 | **llama.cpp**（`llama-cpp-python`），Qwen2.5-3B GGUF Q4（默认，可切 7B） |
| 向量化 | fastembed · `bge-small-zh-v1.5`（CPU/ONNX） |
| OCR | **PaddleOCR PP-OCRv6**（扫描件/图片） |
| 解析 | PyMuPDF / pdfplumber / python-docx |
| 向量库 / 元数据 | LanceDB / SQLite |
| 调度 | APScheduler（每日扫描） |
| 后端 / 前端 | FastAPI / 原生 Web（无需构建） |

---

## 安装（一次性）

环境：Windows + Python 3.12（项目用独立虚拟环境 `.venv`）。

```powershell
# 1) 创建虚拟环境（已创建可跳过）
py -3.12 -m venv .venv

# 2) 安装依赖
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# llama.cpp（CPU 预编译轮子）
.\.venv\Scripts\python.exe -m pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
# PaddleOCR（PP-OCRv6，CPU）
.\.venv\Scripts\python.exe -m pip install paddlepaddle -i https://www.paddlepaddle.org.cn/packages/stable/cpu/
.\.venv\Scripts\python.exe -m pip install paddleocr
```

### 下载本地模型（GGUF，约 2GB）

```powershell
.\.venv\Scripts\python.exe scripts\download_model.py --tier 3b
#  想要更高质量、机器内存足够时再下 7b：
#  .\.venv\Scripts\python.exe scripts\download_model.py --tier 7b
```

> 默认走 **ModelScope（魔搭）**——国内下 Qwen 最稳；失败自动回退 hf-mirror 镜像。
> 强制用 HF：`--source hf`（再加 `--official` 走 huggingface.co）。
>
> 其他模型（bge 中文向量、PP-OCRv6）在**首次使用时自动下载**（走 hf-mirror.com 镜像）。
> 若 bge 中文向量下载超时，会自动降级到多语言向量模型（中文可用，效果略逊）。
> 运行时向量模型**只读本地缓存、永不联网**（`data/embed_cache`），下载只在专门脚本里发生。

#### 中文向量 bge 装不上时（网络差）的手动方案

镜像 CDN 偶尔抽风导致 bge 下不全。两种补救：

```powershell
# 方案 A：网络好的时候重试自动下载
.\.venv\Scripts\python.exe scripts\warm_embed.py

# 方案 B：手动下载后本地安装（最稳）
# 1) 浏览器/下载器打开 https://hf-mirror.com/Qdrant/bge-small-zh-v1.5/tree/main
#    下载这 7 个文件到任一文件夹（model_optimized.onnx 约 90MB 是大头）：
#      config.json  model_optimized.onnx  ort_config.json
#      special_tokens_map.json  tokenizer.json  tokenizer_config.json  vocab.txt
# 2) 安装并校验：
.\.venv\Scripts\python.exe scripts\install_bge.py  <存放上述文件的文件夹>
```

> 注意：bge 维度 512、多语言兜底维度 384。**建议在导入正式合同前就装好 bge**；若已用兜底模型索引过合同后再换 bge，需对相关合同点「重新抽取」以重建向量。

---

## 运行

```powershell
# 方式一：双击 start.bat
# 方式二：
.\start.ps1
# 方式三：
.\.venv\Scripts\python.exe -m backend.main
```

浏览器打开 **http://127.0.0.1:8800**

---

## 使用

1. **合同**页（存量合同管理）：
   - 「上传合同」（PDF / Word / 图片，可多选）或「📁 导入文件夹」（输入本机文件夹路径，
     **递归批量导入**其中所有合同）。后台自动解析、OCR、抽取字段、建索引。
   - **台账视图**（表格）：列出名称/甲方/乙方/到期日(含剩余天数)/金额/状态，可按
     **状态·到期·名称·金额** 筛选排序；顶部**总览统计**（总数/即将到期/已逾期/就绪/处理中/失败）。
   - 「导出 Excel / CSV」一键导出台账；「重试失败」批量重处理出错的合同。
   - 卡片/台账两种视图可切换；状态变「就绪」即可点开详情。
2. **合同详情**：左侧是抽取字段（点「出处」在右侧原文里高亮定位）、重要节点、风险审查、AI 问答；右侧是原文。
   - **重要节点 / 提醒**：系统自动抽取核心事件（到期、生效、**付款、验收、交付、质保、通知**等），
     生成「**待审核**」节点（橙色标记）。**人工确认后才纳入提醒**——可改日期（条件型付款如"验收后30天"
     先存为"待定"，由你补日期）、改启用、删除，或「全部确认」；也可手动新增节点。
   - **风险审查**：点「运行审查」——规则查缺失条款 + AI 标注不利/风险条款，按高/中/低分级，可点回原文。
3. **提醒看板**：顶部是「**待审核节点**」队列（跨合同，逐条确认即纳入提醒）；下方是已确认提醒按紧急度分组；
   可「立即扫描并推送」。**只有已确认节点才会触发推送。**
4. **设置**：
   - 本地模型档位（3B / 7B）切换；
   - **推送渠道**：新增钉钉/飞书/企业微信「群机器人 Webhook」，填 URL（钉钉/飞书可填加签密钥），
     可「测试发送」；
   - 推送隐私开关（默认最小化）。

### 配置 IM 群机器人（拿 Webhook）

- **钉钉**：群设置 → 智能群助手 → 添加机器人 → 自定义 → 安全设置选「加签」→ 复制 Webhook 和密钥。
- **飞书**：群设置 → 群机器人 → 添加自定义机器人 → 复制 Webhook（可选开启签名校验填密钥）。
- **企业微信**：群 → 添加群机器人 → 复制 Webhook（密钥已在 URL 中，无需另填）。

---

## 性能与边界（本机 i7-6700 / 16G 实测预期）

- CPU 推理：抽取一份合同约 **30–60 秒**，问答数秒~十几秒，**非秒回**。
- 抽取/问答结果定位为「**辅助草稿，关键条款人工复核**」；每个字段都能点回原文核对。
- 长合同抽取取首尾约 5000 字（受上下文限制）；检索/问答覆盖全文。
- 默认 3B 模型；内存充裕时可在设置切 7B（需先下载、并关掉占内存的程序）。

---

## 目录结构

```
backend/
  config.py          配置（路径/模型档位/隐私/镜像）
  main.py            FastAPI 入口
  pipeline.py        入库流水线：解析→抽取→派生节点→索引
  parsing/           PDF/Word 解析 + PP-OCRv6 路由
  llm/               llama.cpp 封装 + 抽取/问答
  index/             切块 + bge 向量 + LanceDB 检索
  reminder/          节点派生 + 调度 + 钉钉/飞书/企微推送
  store/             SQLite 表结构与访问层
  api/               REST 接口
frontend/            原生 Web 前端
scripts/             模型下载
data/                合同原文 / 向量库 / 模型 / SQLite（不入库）
tests/               冒烟与端到端测试
```

## 测试

```powershell
.\.venv\Scripts\python.exe tests\smoke.py        # 导入/接口/单元
.\.venv\Scripts\python.exe tests\e2e_index.py    # 解析→向量→检索
```
