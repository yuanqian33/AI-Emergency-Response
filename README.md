# AI Yingji 项目

基于向量数据库的智能问答系统，使用 LlamaIndex 和 Chroma 向量数据库，将文档向量化存储，支持基于语义的检索和 MySQL Text-to-SQL 查询。

## 功能特性

### 文档处理
- ✅ 支持递归读取目录中的所有 Markdown 和 Excel 文件
- ✅ 使用 **MarkdownNodeParser** 智能解析 Markdown 文档
  - 根据标题层级（#, ##, ###）自动分割文档
  - 保留文档元数据和节点间关系
  - 使用 "/" 分隔标题路径
- ✅ 支持异步处理和批量嵌入

### 向量检索
- ✅ 使用 SiliconFlow 平台的 Qwen 系列模型进行向量化
- ✅ 将文档保存到 Chroma 向量数据库
- ✅ 支持基于语义的相似度检索
- ✅ 支持批量问题处理，从 CSV 读取问题并生成答案

### MySQL Text-to-SQL
- ✅ 直接使用中文问题查询 MySQL 数据
- ✅ 自动理解表结构和数据关系
- ✅ 支持复杂查询和统计分析
- ✅ 支持指定特定表查询

### 混合查询引擎
- ✅ 智能整合向量数据库和 MySQL 查询
- ✅ 自动判断结果质量，智能选择最佳数据源
- ✅ 基于相似度分数和回答内容双重判断
- ✅ 支持自定义阈值和回退条件

## 技术栈

- **Python**: 3.11+
- **向量数据库**: Chroma
- **关系数据库**: MySQL
- **嵌入模型**: Qwen/Qwen3-Embedding-8B (SiliconFlow)
- **LLM**: Qwen/Qwen3-30B-A3B-Instruct-2507 (SiliconFlow)
- **框架**: LlamaIndex
- **Text-to-SQL**: SQLTableRetrieverQueryEngine

## 快速开始

### 1. 环境配置

在项目根目录创建 `.env` 文件，配置如下：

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
```

### 2. 安装依赖

```bash
uv sync
```

### 3. 初始化向量数据库

**处理所有文件（推荐）：**
```bash
uv run python scripts/create_vector_store_all.py
```

**只处理 Markdown 文件：**
```bash
uv run python scripts/create_vector_store.py
```

**只处理 Excel 文件：**
```bash
uv run python scripts/create_vector_store_excel.py
```

脚本会：
- 读取文档文件（Markdown 或 Excel）
- 使用 **MarkdownNodeParser** 或 **PandasExcelReader** 解析文档
- 使用 SiliconFlow 的 Qwen3-Embedding-8B 模型生成向量
- 将向量保存到 `./chroma_db` 目录

## 项目结构

```
ai_yinji/
├── src/
│   └── ai_yinji/          # 主包目录
│       ├── __init__.py
│       ├── core/          # 核心功能模块
│       │   ├── vector_store.py      # 向量存储管理
│       │   ├── query_engine.py      # 向量查询引擎
│       │   ├── database.py          # MySQL 数据库连接
│       │   └── sql_query_engine.py  # SQL 自然语言查询引擎
│       ├── loaders/       # 文档加载器
│       │   ├── markdown_loader.py   # Markdown 加载
│       │   └── excel_loader.py      # Excel 加载
│       ├── models/        # 模型配置
│       │   └── model_loader.py      # 模型加载器
│       └── utils/         # 工具模块
│           └── config.py            # 配置管理
├── scripts/               # 脚本目录
│   ├── create_vector_store.py       # 创建 Markdown 向量库
│   ├── create_vector_store_excel.py # 创建 Excel 向量库
│   ├── create_vector_store_all.py   # 创建全部向量库
│   ├── process_questions.py         # 批量处理问题
│   ├── query_example.py             # 向量查询示例
│   ├── query_mysql_example.py       # MySQL Text-to-SQL 查询示例
│   └── hybrid_query_example.py      # 混合查询引擎示例
├── tests/                 # 测试目录
│   ├── test_vector_store.py
│   ├── test_loaders.py
│   ├── test_query_engine.py
│   └── test_sql_query_engine.py
├── docs/                  # 文档目录
│   ├── EXCEL_PROCESSING_GUIDE.md
│   └── README.en.md
├── data/                  # 数据目录
│   ├── md_files/          # Markdown 文档
│   ├── excel_files/       # Excel 文件
│   └── question.csv       # 问题文件
├── chroma_db/             # 向量数据库
├── .env                   # 环境变量配置
├── pyproject.toml         # 项目配置
└── README.md              # 本文档
```

## 使用指南

### 向量数据库查询

使用向量数据库查询文档内容：

```bash
uv run python scripts/query_example.py
```

### 批量处理问题

从 CSV 文件批量读取问题并生成答案：

```bash
uv run python scripts/process_questions.py
```

程序会：
- 从 `data/question.csv` 读取问题
- 使用向量数据库检索相关文档
- 生成答案并保存到 `data/output_answer/answer.csv`

### MySQL Text-to-SQL 查询

使用自然语言查询 MySQL 数据：

```bash
uv run python scripts/query_mysql_example.py
```

这将执行以下操作：
- 自动连接到 MySQL 数据库
- 读取所有表的结构和注释
- 使用 LLM 将中文问题转换为 SQL 查询
- 执行查询并返回自然语言答案

**示例查询**：
- "企业基本信息表中有多少条记录？"
- "统计各类特殊作业的数量"
- "查询最近的10条企业安全承诺记录"

#### 代码示例

**基本用法**：
```python
from ai_yinji import query_mysql_with_nl
from ai_yinji.models.model_loader import get_model_loaders

# 初始化模型
get_model_loaders()

# 执行自然语言查询
result = query_mysql_with_nl("企业基本信息表中有多少条记录？")
print(result['answer'])
```

**指定特定表查询**：
```python
from ai_yinji import create_sql_query_engine

# 创建查询引擎，指定要查询的表
query_engine = create_sql_query_engine(
    tables=["base_t_enterprise_draft", "t_dhzy"]
)

# 执行查询
response = query_engine.query("统计动火作业的数量")
print(response)
```

**获取所有表**：
```python
from ai_yinji import get_all_tables

tables = get_all_tables()
print(f"数据库共有 {len(tables)} 张表")
```

### 混合查询引擎（推荐）

智能整合向量数据库和 MySQL 查询，自动选择最佳数据源：

```bash
uv run python scripts/hybrid_query_example.py
```

#### 工作原理

1. 优先查询向量数据库（适合法规政策类问题）
2. 检查相似度分数和回答质量
3. 如果结果不理想，自动回退到 MySQL Text-to-SQL
4. 返回最准确的答案

#### 判断逻辑

- 相似度分数 < 0.7 → 触发 MySQL 查询
- 相似度分数 < 0.8 且回答包含"无法确定"等关键词 → 触发 MySQL 查询
- 否则使用向量数据库结果

#### 代码示例

```python
from ai_yinji import HybridQueryEngine

# 创建混合查询引擎
engine = HybridQueryEngine(
    similarity_threshold=0.7,      # 相似度阈值
    quality_check_threshold=0.8,   # 质量检查阈值
    enable_fallback=True           # 启用MySQL回退
)

# 执行查询
result = engine.query("2025年3月22日开停车企业数量？")
print(f"答案: {result['answer']}")
print(f"数据来源: {result['source']}")  # 'vector_db' 或 'mysql'
print(f"元数据: {result['metadata']}")
```

#### 返回格式

```python
{
    'answer': '具体答案内容',
    'source': 'vector_db' | 'mysql',
    'metadata': {
        'max_similarity_score': 0.65,
        'avg_similarity_score': 0.58,
        'fallback_triggered': True,
        'fallback_reason': '低相似度分数且回答质量差',
        'num_sources': 5
    }
}
```

#### 配置参数

**核心参数**：
- `similarity_threshold` (默认 0.7)：相似度阈值，低于此值可能触发 MySQL 查询
- `quality_check_threshold` (默认 0.8)：质量检查阈值，低于此值会检查回答质量
- `fallback_keywords`：触发回退的关键词列表
- `enable_fallback` (默认 True)：是否启用 MySQL 回退功能

**调整策略**：

更激进（更容易回退到 MySQL）：
```python
engine = HybridQueryEngine(
    similarity_threshold=0.75,
    quality_check_threshold=0.85
)
```

更保守（主要使用向量库）：
```python
engine = HybridQueryEngine(
    similarity_threshold=0.6,
    quality_check_threshold=0.7
)
```

#### 适用场景

**向量数据库适合**：
- 法规政策查询
- 文档内容检索
- 概念解释
- 历史记录查询

**MySQL 适合**：
- 数据统计分析
- 实时数量查询
- 结构化数据查询
- 日期范围查询

### 运行测试

```bash
uv run pytest tests/
```

## 高级配置

### RAG 配置优化

#### Tree Summarize 模式（推荐）

```python
query_engine = index.as_query_engine(
    similarity_top_k=10,
    response_mode="tree_summarize",
    node_postprocessors=[
        SimilarityPostprocessor(similarity_cutoff=0.7)
    ]
)
```

#### Refine 模式

```python
query_engine = index.as_query_engine(
    similarity_top_k=5,
    response_mode="refine",
    node_postprocessors=[
        SimilarityPostprocessor(similarity_cutoff=0.7)
    ]
)
```

## 依赖包

主要依赖：
- `llama-index` - LlamaIndex 核心库
- `chromadb` - Chroma 向量数据库
- `llama-index-embeddings-openai` - OpenAI 兼容的嵌入模型
- `llama-index-vector-stores-chroma` - Chroma 向量存储
- `llama-index-readers-database` - SQL 数据库读取器
- `sqlalchemy` - SQL 工具包
- `mysql-connector-python` - MySQL 连接器
- `python-dotenv` - 环境变量管理

## 注意事项

1. **环境配置**：确保在 `.env` 文件中配置了正确的 API Key 和 MySQL 连接信息
2. **首次运行**：向量化过程可能需要较长时间（取决于文档数量）
3. **向量数据库**：存储在 `./chroma_db` 目录中，可持久化使用
4. **检索参数**：`similarity_top_k` 参数控制检索文档数量，建议范围 5-15
5. **Text-to-SQL**：需要 MySQL 数据库已导入数据和表结构（包含注释）
6. **混合查询引擎**：会初始化两个查询引擎，首次调用可能较慢


# 后续优化方案
 ## RAG检索改进：相似度检索+BM25查询
  向量数据库换成Weaviate，这样就可以混合检索了，即使 相似度检索+BM25查询。
 ## 微调
  - 微调LLM大模型。
 ## 

