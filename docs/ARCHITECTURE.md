# AI Yingji 开发架构和流程文档

## 目录

1. [系统架构概述](#系统架构概述)
2. [技术栈](#技术栈)
3. [模块设计](#模块设计)
4. [数据流程](#数据流程)
5. [开发流程](#开发流程)
6. [API接口说明](#api接口说明)
7. [配置说明](#配置说明)

---

## 系统架构概述

### 整体架构

AI Yingji 是一个基于 RAG（检索增强生成）和 Text-to-SQL 的混合智能问答系统，专门用于危化品安全生产监管领域。系统采用双层查询架构，能够同时处理文档类问题和结构化数据查询。

```
┌─────────────────────────────────────────────────────────────┐
│                      用户查询接口                              │
└───────────────────────┬───────────────────────────────────────┘
                        │
                        ▼
        ┌───────────────────────────────┐
        │    HybridQueryEngine         │
        │    (混合查询引擎)             │
        └───────────┬───────────────────┘
                    │
        ┌───────────┴───────────┐
        │                       │
        ▼                       ▼
┌───────────────┐      ┌───────────────┐
│  向量数据库    │      │  MySQL数据库   │
│  查询引擎      │      │  查询引擎      │
│               │      │               │
│ - 文档检索     │      │ - Text-to-SQL │
│ - 语义匹配     │      │ - 结构化查询   │
│ - 法规政策     │      │ - 数据统计     │
└───────┬───────┘      └───────┬───────┘
        │                       │
        ▼                       ▼
┌───────────────┐      ┌───────────────┐
│   ChromaDB    │      │    MySQL      │
│  向量存储      │      │   关系数据库   │
└───────────────┘      └───────────────┘
```

### 核心特性

1. **混合查询架构**
   - 优先使用向量数据库检索（适合法规政策类问题）
   - 自动质量评估和回退机制
   - 必要时切换到 MySQL Text-to-SQL 查询

2. **智能回退策略**
   - 基于相似度分数判断结果质量
   - 检测回答中的低质量关键词
   - 自动触发 MySQL 查询回退

3. **多数据源支持**
   - Markdown 文档（法规、政策文件）
   - Excel 表格（数据表结构说明）
   - MySQL 数据库（结构化业务数据）

4. **句子拆分处理**
   - 支持复杂多句查询
   - 自动拆分并分别处理每个子问题
   - 合并多个子问题的答案

---

## 技术栈

### 核心框架

- **Python**: 3.11+
- **LlamaIndex**: 0.14.6+ - RAG 框架，提供向量检索和 Text-to-SQL 能力
- **ChromaDB**: 1.2.1+ - 向量数据库，持久化存储文档向量
- **MySQL**: 关系数据库，存储结构化业务数据
- **SQLAlchemy**: 2.0+ - Python SQL 工具包和 ORM

### AI 模型服务

- **SiliconFlow API**: 提供 Qwen 系列模型服务
  - **Embedding 模型**: `Qwen/Qwen3-Embedding-8B` - 用于文档向量化
  - **LLM 模型**: `Qwen/Qwen3-30B-A3B-Instruct-2507` - 用于文本生成和 SQL 生成

### 主要依赖包

```toml
# 核心依赖
llama-index>=0.14.6                    # RAG 框架核心
llama-index-embeddings-openai>=0.5.1   # OpenAI 兼容的嵌入模型接口
llama-index-embeddings-openai-like>=0.2.2  # OpenAI-like 嵌入模型
llama-index-llms-openai-like>=0.5.3   # OpenAI-like LLM 接口
llama-index-vector-stores-chroma>=0.5.3  # Chroma 向量存储
llama-index-readers-file>=0.1.0       # 文件读取器
llama-index-readers-database>=0.2.0   # 数据库读取器

# 数据存储
chromadb>=1.2.1                       # 向量数据库
mysql-connector-python>=8.0.0         # MySQL 连接器
sqlalchemy>=2.0.0                     # SQL 工具包

# 数据处理
pandas>=2.0.0                         # 数据处理
openpyxl>=3.1.0                       # Excel 文件处理

# 工具库
python-dotenv>=1.2.0                 # 环境变量管理
loguru>=0.7.0                         # 日志管理
```

### 开发工具

- **uv**: 包管理和虚拟环境管理
- **pytest**: 单元测试框架（开发依赖）

---

## 模块设计

### 项目结构

```
ai_yinji/
├── src/ai_yinji/              # 主包目录
│   ├── core/                  # 核心功能模块
│   │   ├── vector_store.py           # 向量存储管理
│   │   ├── query_engine.py           # 向量查询引擎
│   │   ├── sql_query_engine.py       # SQL 查询引擎
│   │   ├── hybrid_query_engine.py    # 混合查询引擎
│   │   ├── database.py               # MySQL 数据库连接
│   │   └── sentence_splitter.py      # 句子拆分工具
│   ├── loaders/               # 数据加载器
│   │   ├── markdown_loader.py        # Markdown 文档加载
│   │   └── excel_loader.py           # Excel 文档加载
│   ├── models/                # 模型管理
│   │   └── model_loader.py           # 模型加载器（单例模式）
│   ├── services/              # 服务层
│   │   └── batch_query_services.py   # 批量查询服务
│   ├── utils/                 # 工具模块
│   │   └── config.py                # 配置管理
│   └── mysql_utils.py         # MySQL 工具函数
├── scripts/                   # 脚本目录
│   ├── create_vector/         # 向量库创建脚本
│   ├── excel_to_mysql/        # Excel 导入 MySQL 脚本
│   ├── process_questions.py   # 批量问题处理
│   └── test_hybrid_single.py   # 单条查询测试
├── data/                      # 数据目录
│   ├── md_files/              # Markdown 文档
│   ├── excel_files/           # Excel 文件
│   └── question.csv           # 问题文件
├── chroma_db/                 # 向量数据库存储目录
└── docs/                      # 文档目录
```

### 核心模块详解

#### 1. core/vector_store.py

**职责**: 管理 ChromaDB 向量数据库的创建和加载

**主要功能**:
- `create_chroma_client()`: 创建 ChromaDB 客户端
- `create_vector_store()`: 创建向量存储和存储上下文
- `load_vector_index()`: 加载已有的向量索引
- `create_index_from_nodes()`: 从节点创建向量索引

**关键特性**:
- 支持持久化存储（本地文件系统）
- 延迟初始化 embedding 模型
- 错误处理和日志记录

#### 2. core/query_engine.py

**职责**: 向量数据库查询引擎管理

**主要功能**:
- `create_query_engine()`: 创建查询引擎，支持多种响应模式
- `process_single_question()`: 处理单个问题
- `query_with_scores()`: 查询并返回相似度分数信息

**响应模式**:
- `tree_summarize`: 树形总结模式（推荐），适合多文档检索
- `refine`: 精炼模式，逐步优化答案
- `compact`: 紧凑模式，快速响应

**后处理器**:
- `SimilarityPostprocessor`: 基于相似度阈值过滤结果

#### 3. core/sql_query_engine.py

**职责**: MySQL Text-to-SQL 查询引擎

**主要功能**:
- `create_sql_query_engine()`: 创建 SQL 查询引擎
- `query_from_mysql()`: 执行自然语言到 SQL 的查询
- 自动业务规则验证
- 模糊查询回退机制

**业务规则**:
1. **企业编码关联规则**: 包含 `org_code` 的表必须关联企业基础表
2. **数据有效性规则**: 自动过滤已删除和未审核数据
3. **特殊作业时间范围规则**: 处理计划阶段和实施阶段的时间范围

**模糊查询回退**:
- 精确查询无结果时自动切换到模糊查询（LIKE）
- 检测空结果关键词并触发回退
- 返回查询类型和回退状态元数据

#### 4. core/hybrid_query_engine.py

**职责**: 混合查询引擎，整合向量数据库和 MySQL 查询

**主要功能**:
- `HybridQueryEngine`: 混合查询引擎类
- `query()`: 执行混合查询，自动选择最佳数据源

**工作流程**:
1. 先查询向量数据库
2. 评估结果质量（相似度分数 + 回答内容）
3. 如质量不佳，回退到 MySQL 查询
4. 返回最佳结果

**判断逻辑**:
```python
if max_similarity_score < similarity_threshold:
    # 直接回退到 MySQL
    fallback_to_mysql()
elif (similarity_threshold <= max_similarity_score < quality_check_threshold 
      and contains_low_quality_keywords(answer)):
    # 质量检查区间且回答质量差，回退到 MySQL
    fallback_to_mysql()
else:
    # 使用向量数据库结果
    return vector_result
```

**延迟初始化**:
- 使用线程安全的延迟初始化模式
- 避免导入时加载资源
- 支持多线程环境

#### 5. core/sentence_splitter.py

**职责**: 将复杂多句查询拆分为独立句子

**主要功能**:
- `split_sentences()`: 使用 LLM 智能拆分句子

**实现方式**:
- 使用 LLM 进行语义理解拆分
- JSON 格式返回拆分结果
- 备用方案：正则表达式拆分

#### 6. loaders/markdown_loader.py

**职责**: 加载和解析 Markdown 文档

**主要功能**:
- `load_markdown_documents()`: 递归加载目录中的所有 .md 文件
- `parse_markdown_nodes()`: 使用 MarkdownNodeParser 解析文档为节点

**特性**:
- 根据标题层级（#, ##, ###）自动分割文档
- 保留文档元数据和节点间关系
- 使用 "/" 分隔标题路径

#### 7. loaders/excel_loader.py

**职责**: 加载和解析 Excel 文档

**主要功能**:
- `load_excel_documents()`: 加载 Excel 文件
- `parse_excel_nodes()`: 解析为节点，支持自定义 chunk 大小

**特性**:
- 支持 .xlsx 和 .xls 格式
- 可配置是否合并所有行为一个文档
- 使用 SimpleNodeParser 进行文本分块

#### 8. models/model_loader.py

**职责**: 管理 LLM 和 Embedding 模型的加载

**主要功能**:
- `OpenAiLikeModelLoader`: 单例模式的模型加载器
- `get_model_loaders()`: 获取模型加载器实例

**特性**:
- 单例模式，避免重复初始化
- 延迟初始化，按需加载
- 自动配置 LlamaIndex Settings
- 支持 SiliconFlow API

#### 9. services/batch_query_services.py

**职责**: 批量查询服务

**主要功能**:
- `read_questions_from_csv()`: 从 CSV 读取问题列表
- `process_from_vector()`: 批量处理向量数据库查询
- `process_from_hybrid()`: 批量处理混合查询

**特性**:
- 支持多种编码格式（UTF-8, GBK, GB2312）
- 自动处理句子拆分
- 生成带时间戳的输出文件

#### 10. utils/config.py

**职责**: 配置管理

**主要配置项**:
- API 配置（SiliconFlow）
- 模型配置（LLM 和 Embedding）
- 路径配置（数据目录、向量库路径）
- MySQL 配置
- 查询引擎默认配置

#### 11. mysql_utils.py

**职责**: MySQL 数据库工具函数

**主要功能**:
- `create_db_engine()`: 创建数据库引擎（支持连接池）
- `create_sql_database()`: 创建 SQLDatabase 对象
- `get_table_columns()`: 获取表结构信息
- `detect_tables_with_org_code()`: 检测包含企业编码的表
- `detect_status_fields()`: 检测状态字段
- `build_sql_generation_rules()`: 构建 SQL 生成规则

---

## 数据流程

### 1. 文档向量化流程

```
┌──────────────┐
│ 原始文档      │
│ (MD/Excel)   │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ 文档加载器    │
│ - Markdown   │
│ - Excel      │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ 节点解析器    │
│ - Markdown   │
│   NodeParser │
│ - Simple     │
│   NodeParser │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ Embedding    │
│ 模型向量化    │
│ (Qwen3-8B)   │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ ChromaDB     │
│ 向量存储      │
└──────────────┘
```

**详细步骤**:

1. **文档加载阶段**
   - Markdown: 使用 `SimpleDirectoryReader` 递归读取 .md 文件
   - Excel: 使用 `PandasExcelReader` 读取 .xlsx/.xls 文件

2. **节点解析阶段**
   - Markdown: 使用 `MarkdownNodeParser`，根据标题层级分割
   - Excel: 使用 `SimpleNodeParser`，按 chunk_size 分割

3. **向量化阶段**
   - 使用 Qwen3-Embedding-8B 模型生成向量
   - 批量处理，提高效率

4. **存储阶段**
   - 保存到 ChromaDB 持久化存储
   - 保留文档元数据（文件类型、来源等）

### 2. 查询流程

#### 2.1 混合查询流程

```
用户问题
    │
    ▼
句子拆分（可选）
    │
    ▼
┌─────────────────┐
│ HybridQueryEngine│
└────────┬────────┘
         │
    ┌────┴────┐
    │         │
    ▼         ▼
┌────────┐ ┌────────┐
│向量查询│ │SQL查询 │
└───┬────┘ └───┬────┘
    │         │
    ▼         ▼
┌────────┐ ┌────────┐
│结果评估│ │SQL执行 │
└───┬────┘ └───┬────┘
    │         │
    └────┬────┘
         │
    ┌────┴────┐
    │质量判断 │
    └────┬────┘
         │
    ┌────┴────┐
    │         │
    ▼         ▼
使用向量结果  回退到SQL
    │         │
    └────┬────┘
         │
    ┌────┴────┐
    │合并答案 │
    └────┬────┘
         │
    ┌────┴────┐
    │返回结果 │
    └─────────┘
```

#### 2.2 向量查询详细流程

```
用户问题
    │
    ▼
┌──────────────┐
│ 问题向量化    │
│ (Embedding)   │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ 向量相似度检索 │
│ (Top-K)       │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ 相似度过滤     │
│ (Postprocessor)│
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ LLM 生成答案  │
│ (Tree Summarize)│
└──────┬───────┘
       │
       ▼
   返回答案
```

#### 2.3 SQL 查询详细流程

```
用户问题
    │
    ▼
┌──────────────┐
│ 表结构检索     │
│ (SQLTable     │
│  Retriever)   │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ 业务规则注入   │
│ (SQL Rules)   │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ LLM 生成 SQL  │
│ (Text-to-SQL) │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ SQL 执行      │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ 结果检测      │
│ (空结果?)     │
└──────┬───────┘
       │
    ┌──┴──┐
    │     │
   否     是
    │     │
    ▼     ▼
返回结果  模糊查询回退
    │     │
    └──┬──┘
       │
   返回结果
```

### 3. 数据流向总结

**写入流程**:
```
文档文件 → 加载器 → 节点解析 → 向量化 → ChromaDB
Excel文件 → MySQL导入脚本 → MySQL数据库
```

**读取流程**:
```
用户问题 → 混合查询引擎 → [向量检索 | SQL查询] → 结果融合 → 答案返回
```

---

## 开发流程

### 1. 环境配置

#### 1.1 安装 Python 环境

- Python 3.11 或更高版本
- 推荐使用 `uv` 进行包管理

#### 1.2 安装依赖

```bash
# 使用 uv 安装依赖
uv sync

# 或使用 pip
pip install -e .
```

#### 1.3 配置环境变量

在项目根目录创建 `.env` 文件：

```env
# SiliconFlow API 配置
OPENAI_API_KEY=your_api_key_here
OPENAI_API_BASE=https://api.siliconflow.cn/v1

# 模型配置
EMBEDDING_MODEL=Qwen/Qwen3-Embedding-8B
LLM_MODEL=Qwen/Qwen3-30B-A3B-Instruct-2507

# MySQL 数据库配置
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_DATABASE=ai_yingji
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_POOL_SIZE=5
```

### 2. 数据准备

#### 2.1 准备文档数据

- **Markdown 文档**: 放置在 `data/md_files/` 目录
  - 支持递归读取子目录
  - 文件格式: `.md`
  - 内容: 法规、政策文件等

- **Excel 文档**: 放置在 `data/excel_files/` 目录
  - 文件格式: `.xlsx` 或 `.xls`
  - 内容: 数据表结构说明等

#### 2.2 创建向量数据库

**方式一: 创建所有文档的向量库（推荐）**

```bash
uv run python scripts/create_vector/create_vector_store_all.py
```

**方式二: 分别创建**

```bash
# 只创建 Markdown 向量库
uv run python scripts/create_vector/create_vector_store.py

# 只创建 Excel 向量库
uv run python scripts/create_vector/create_vector_store_excel.py
```

**执行过程**:
1. 加载文档文件
2. 解析为节点
3. 使用 Embedding 模型向量化
4. 保存到 `chroma_db/` 目录

#### 2.3 导入 MySQL 数据

**步骤 1: 导入 Excel 数据到 MySQL**

```bash
uv run python scripts/excel_to_mysql/import_excel_to_mysql.py
```

**步骤 2: 添加表注释**

```bash
uv run python scripts/excel_to_mysql/add_table_comments.py
```

**步骤 3: 添加列注释**

```bash
uv run python scripts/excel_to_mysql/add_column_comments.py
```

**步骤 4: 验证注释**

```bash
uv run python scripts/excel_to_mysql/check_table_comments.py
```

### 3. 开发脚本使用

#### 3.1 单条查询测试

用于调试和分析单个问题的查询过程：

```bash
uv run python scripts/test_hybrid_single.py
```

**功能**:
- 测试混合查询引擎
- 显示详细的查询过程
- 输出相似度分数和元数据
- 支持句子拆分测试

#### 3.2 批量问题处理

从 CSV 文件读取问题并批量生成答案：

```bash
uv run python scripts/process_questions.py
```

**输入文件**: `data/question.csv`
**输出文件**: `data/output_answer/answer-{timestamp}.csv`

**CSV 格式**:
```csv
id,question
1,全市有多少家危化品企业？
2,涉及动火作业的企业有哪些？
```

#### 3.3 向量查询示例

测试向量数据库查询：

```bash
uv run python scripts/query_chroma_example.py
```

### 4. 测试流程

#### 4.1 运行单元测试

```bash
# 运行所有测试
uv run pytest tests/

# 运行特定测试文件
uv run pytest tests/test_sql_rules.py

# 带覆盖率
uv run pytest tests/ --cov=src/ai_yinji
```

#### 4.2 测试 SQL 规则

```bash
uv run python tests/test_sql_rules.py
```

**测试内容**:
- 数据库元数据检测
- 规则文本生成
- SQL 查询规则应用
- 企业编码关联验证
- 状态字段过滤验证

#### 4.3 测试模糊查询

```bash
uv run python tests/test_fuzzy_query.py
```

### 5. 部署流程

#### 5.1 服务器部署准备

参考 `服务器部署/操作步骤.md` 文档

**主要步骤**:

1. **配置服务器环境**
   - 安装 Python 3.11+
   - 安装 MySQL 数据库
   - 配置网络和防火墙

2. **部署 LLM 服务**（可选，如果使用本地模型）
   - 部署 embedding 服务: `服务器部署/start_llm_scripts/embedding_server.py`
   - 部署 LLM 服务: `服务器部署/start_llm_scripts/start_vllm.sh`
   - 部署代理服务: `服务器部署/start_llm_scripts/proxy_server.py`

3. **部署应用代码**
   - 上传项目代码
   - 安装依赖: `uv sync`
   - 配置 `.env` 文件
   - 创建向量数据库

4. **启动服务**
   - 配置系统服务（systemd）
   - 设置自动启动
   - 配置日志轮转

#### 5.2 生产环境配置

**性能优化**:
- 调整 MySQL 连接池大小
- 配置 ChromaDB 索引参数
- 设置合适的相似度阈值
- 启用查询结果缓存（如需要）

**监控和日志**:
- 使用 loguru 记录查询日志
- 监控 API 调用频率
- 跟踪查询性能指标

---

## API接口说明

### HybridQueryEngine

混合查询引擎的主要接口。

#### 初始化

```python
from ai_yinji.core.hybrid_query_engine import HybridQueryEngine

engine = HybridQueryEngine(
    similarity_threshold=0.65,        # 相似度阈值
    quality_check_threshold=0.7,     # 质量检查阈值
    enable_fallback=True,            # 启用MySQL回退
    similarity_top_k=10,             # 检索文档数量
    response_mode="tree_summarize",  # 响应模式
    db_collection_name="documents",  # ChromaDB collection名称
    tables=None                      # MySQL表列表，None表示所有表
)
```

#### 查询方法

```python
result = engine.query(question: str) -> Dict[str, Any]
```

**参数**:
- `question`: 问题文本（字符串）

**返回值**:
```python
{
    'answer': str,              # 答案内容
    'source': str,              # 数据来源: 'vector_db' 或 'mysql'
    'metadata': {
        'max_similarity_score': float,    # 最高相似度分数
        'avg_similarity_score': float,     # 平均相似度分数
        'num_sources': int,                # 检索到的文档数
        'fallback_triggered': bool,        # 是否触发回退
        'fallback_reason': str,            # 回退原因（如果触发）
        'sql_query_type': str,             # SQL查询类型: 'exact' 或 'fuzzy'
        'fuzzy_fallback': bool,            # 是否使用模糊查询回退
        'scores': List[float]              # 所有相似度分数列表
    }
}
```

### SQL 查询引擎

#### 直接查询 MySQL

```python
from ai_yinji.core.sql_query_engine import query_from_mysql

result = query_from_mysql(
    question: str,
    tables: Optional[List[str]] = None,
    enable_fuzzy_fallback: bool = True
) -> Dict[str, Any]
```

**返回值**:
```python
{
    'answer': str,              # 答案内容
    'query_type': str,          # 'exact' 或 'fuzzy'
    'fallback_triggered': bool, # 是否触发模糊查询回退
    'source': Any,             # 查询的源节点
    'exact_result': str        # 精确查询的结果（如果有）
}
```

#### 创建 SQL 查询引擎

```python
from ai_yinji.core.sql_query_engine import create_sql_query_engine

query_engine = create_sql_query_engine(
    tables: Optional[List[str]] = None,
    enable_query_rules: bool = True
)
```

### 向量查询引擎

#### 创建查询引擎

```python
from ai_yinji.core.vector_store import load_vector_index
from ai_yinji.core.query_engine import create_query_engine

index = load_vector_index()
query_engine = create_query_engine(
    index,
    similarity_top_k=10,
    response_mode="tree_summarize",
    similarity_cutoff=0.7
)
```

#### 执行查询

```python
from ai_yinji.core.query_engine import query_with_scores

result = query_with_scores(query_engine, question)
```

### 批量查询服务

#### 批量处理混合查询

```python
from ai_yinji.services.batch_query_services import process_from_hybrid

results = process_from_hybrid(
    question_file="data/question.csv",
    output_file="data/output_answer/result.csv"
)
```

### 句子拆分

```python
from ai_yinji.core.sentence_splitter import split_sentences

sentences = split_sentences("问题1。问题2？问题3！")
# 返回: ["问题1", "问题2", "问题3"]
```

---

## 配置说明

### 环境变量配置

所有配置通过 `.env` 文件管理，使用 `python-dotenv` 加载。

#### API 配置

```env
OPENAI_API_KEY=your_api_key_here
OPENAI_API_BASE=https://api.siliconflow.cn/v1
```

#### 模型配置

```env
# Embedding 模型（用于向量化）
EMBEDDING_MODEL=Qwen/Qwen3-Embedding-8B

# LLM 模型（用于文本生成和SQL生成）
LLM_MODEL=Qwen/Qwen3-30B-A3B-Instruct-2507
```

#### MySQL 配置

```env
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_DATABASE=ai_yingji
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_POOL_SIZE=5
```

### 代码配置

#### Config 类

`src/ai_yinji/utils/config.py` 中的 `Config` 类提供配置常量：

```python
from ai_yinji.utils.config import Config

# 路径配置
Config.DATA_DIR                    # data/
Config.MD_FILES_DIR                # data/md_files/
Config.EXCEL_FILES_DIR             # data/excel_files/
Config.CHROMA_DB_PATH              # chroma_db/

# 默认配置
Config.DEFAULT_SIMILARITY_TOP_K    # 10
Config.DEFAULT_RESPONSE_MODE       # "tree_summarize"
Config.DEFAULT_SIMILARITY_CUTOFF   # 0.7
```

### 混合查询引擎配置

#### 推荐配置

**默认配置（平衡模式）**:
```python
engine = HybridQueryEngine(
    similarity_threshold=0.65,
    quality_check_threshold=0.7,
    enable_fallback=True,
    similarity_top_k=10
)
```

**激进模式（更容易回退到 MySQL）**:
```python
engine = HybridQueryEngine(
    similarity_threshold=0.75,
    quality_check_threshold=0.85,
    enable_fallback=True
)
```

**保守模式（主要使用向量库）**:
```python
engine = HybridQueryEngine(
    similarity_threshold=0.6,
    quality_check_threshold=0.7,
    enable_fallback=True
)
```

### SQL 查询规则配置

SQL 查询引擎自动应用业务规则，无需手动配置。规则包括：

1. **企业编码关联规则**: 自动检测并关联企业基础表
2. **数据有效性规则**: 自动过滤已删除和未审核数据
3. **特殊作业时间范围规则**: 处理计划阶段和实施阶段

如需禁用规则（仅用于调试）:
```python
query_engine = create_sql_query_engine(enable_query_rules=False)
```

### 性能调优建议

1. **相似度阈值调整**
   - 提高阈值：更严格，减少误匹配
   - 降低阈值：更宽松，增加召回率

2. **Top-K 调整**
   - 增加 top_k：更多上下文，但可能包含噪声
   - 减少 top_k：更精准，但可能遗漏信息

3. **响应模式选择**
   - `tree_summarize`: 适合多文档检索（推荐）
   - `refine`: 适合需要逐步优化的场景
   - `compact`: 适合快速响应场景

4. **MySQL 连接池**
   - 根据并发量调整 `MYSQL_POOL_SIZE`
   - 监控连接使用情况

---

## 总结

AI Yingji 项目采用现代化的 RAG + Text-to-SQL 混合架构，通过智能回退机制实现了文档问答和结构化数据查询的统一。系统具有良好的模块化设计、清晰的职责划分和完善的配置管理，便于开发、测试和部署。

**核心优势**:
- 混合查询架构，自动选择最佳数据源
- 智能回退机制，提高查询成功率
- 完善的业务规则，确保数据准确性
- 模块化设计，易于扩展和维护

**适用场景**:
- 法规政策类问题 → 向量数据库
- 数据统计类问题 → MySQL Text-to-SQL
- 复杂多句问题 → 句子拆分 + 混合查询

---

*文档版本: 1.0*  
*最后更新: 2025-01-XX*

