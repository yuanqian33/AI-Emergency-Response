# SQL查询规则功能说明

## 概述

为SQL查询引擎添加了自动业务规则验证功能，确保生成的SQL查询符合企业数据管理的业务要求。

## 功能特性

### 1. 企业编码关联规则

**规则描述**：
- 当查询涉及包含 `org_code` 字段的表时，必须与 `base_t_enterprise_draft` 企业基础表关联
- 确保企业数据的有效性：`delete_status=0`（未删除）且 `check_status=2`（已审核）

**适用场景**：
- 自动检测所有包含 `org_code` 字段的表
- 生成SQL时自动添加企业基础表关联
- 确保查询结果仅返回有效企业数据

### 2. 主表数据有效性规则

**规则描述**：
- 对于包含"删除状态"和"审核状态"字段的数据表（`enterprise_promise` 除外），需确保数据为有效数据
- 删除状态必须为未删除
- 审核状态必须为已审核

**字段名自动检测**：
系统会自动检测以下类型的字段名：
- **删除状态**：`delete_status`, `deleted`, `delete_flag`, `is_deleted`, `del_flag`
- **审核状态**：`check_status`, `audit_status`, `approve_status`, `status`

**适用场景**：
- 自动识别包含状态字段的表
- 生成SQL时自动添加状态过滤条件
- 确保查询结果仅返回有效业务数据

### 3. 特殊作业时间范围规则

**规则描述**：
特殊作业的时间范围由两个阶段共同构成：
- **计划阶段**：作业计划开始时间（`start_time`）至作业计划结束时间（`end_time`）
- **实施阶段**：作业实施开始时间（`zysskssj`）至作业实施结束时间（`zyssjssj`）

**适用表**：
- `t_dhzy` - 动火作业
- `t_dlzy` - 断路作业
- `t_dtzy` - 动土作业
- `t_dzzy` - 吊装作业
- `t_gczy` - 高处作业
- `t_lsydzy` - 临时用电
- `t_mbcdzy` - 盲板抽堵作业
- `t_sxkjzy` - 受限空间

## 使用方法

### 基本用法

```python
from ai_yinji.core.sql_query_engine import create_sql_query_engine

# 创建查询引擎（默认启用规则）
query_engine = create_sql_query_engine()

# 执行查询
response = query_engine.query("查询所有有效的企业名称")
```

### 在混合查询引擎中使用

混合查询引擎会自动应用这些规则：

```python
from ai_yinji.core.hybrid_query_engine import HybridQueryEngine

# 创建混合查询引擎
engine = HybridQueryEngine(
    similarity_threshold=0.65,
    enable_fallback=True  # SQL引擎会使用规则
)

# 执行查询
result = engine.query("全市有多少家有效企业？")
```

### 禁用规则（不推荐）

如需禁用规则（仅用于调试）：

```python
query_engine = create_sql_query_engine(enable_query_rules=False)
```

## 技术实现

### 规则构建流程

1. **元数据检测**：查询数据库表结构，检测字段信息
2. **规则生成**：根据检测结果生成业务规则文本
3. **Prompt增强**：将规则文本注入到SQL生成的Prompt中
4. **LLM执行**：LLM根据规则生成符合要求的SQL查询

### 核心函数

#### 数据库元数据检测
```python
# 获取表的所有列
columns = get_table_columns(engine, table_name)

# 检测包含org_code的表
tables_with_org_code = detect_tables_with_org_code(engine, tables)

# 检测状态字段
delete_field, check_field = detect_status_fields(engine, table_name)
```

#### 规则构建
```python
# 构建SQL生成规则
rules_text = build_sql_generation_rules(engine, tables)
```

## 测试

运行测试脚本验证功能：

```bash
python scripts/test_sql_rules.py
```

测试内容：
- 数据库元数据检测
- 规则文本生成
- SQL查询规则应用
- 企业编码关联验证
- 状态字段过滤验证

## 注意事项

1. **性能影响**：规则检测会增加少量初始化时间，但查询性能不受影响
2. **字段识别**：系统会根据常见的字段命名模式进行识别，支持多种命名方式
3. **规则优先级**：业务规则优先于LLM生成的其他逻辑
4. **错误处理**：如果规则检测失败，系统会回退到默认行为并记录警告日志

## 模糊查询回退功能

### 功能描述

当精确查询（使用=等精确匹配）无法找到结果时，系统会自动回退到模糊查询（使用LIKE和通配符%），提高查询成功率。

### 工作流程

1. **第一次尝试**：执行精确查询
2. **结果检测**：检查是否返回空结果或结果数量过少
3. **智能回退**：如果需要，生成模糊查询并重新执行
4. **结果返回**：返回找到的结果，标注使用的查询方式

### 触发条件

系统会自动检测以下情况并触发模糊查询回退：
- 响应文本包含"没有"、"未找到"、"无数据"等关键词
- 返回结果数量低于配置的阈值（默认1条）
- 响应明确表示找不到匹配的数据

### 使用示例

```python
from ai_yinji.core.sql_query_engine import query_from_mysql

# 精确查询成功
result = query_from_mysql("江苏某某化工有限公司")
# 返回：{'answer': '...', 'query_type': 'exact', 'fallback_triggered': False}

# 精确查询无结果，自动切换到模糊查询
result = query_from_mysql("化工企业")
# 返回：{'answer': '找到15家企业...', 'query_type': 'fuzzy', 'fallback_triggered': True}
```

### 在混合查询引擎中的应用

混合查询引擎自动集成了模糊查询回退功能：

```python
from ai_yinji.core.hybrid_query_engine import HybridQueryEngine

engine = HybridQueryEngine(
    similarity_threshold=0.65,
    enable_fallback=True  # 启用MySQL回退（包含模糊查询）
)

result = engine.query("化工企业有多少家？")
# 如果向量查询不理想，会自动使用MySQL查询
# MySQL查询如果精确匹配无结果，会进一步使用模糊查询
```

### 元数据信息

模糊查询功能会在返回结果中添加以下元数据：

```python
{
    'query_type': 'exact' | 'fuzzy',      # 查询方式
    'fallback_triggered': True,           # 是否触发了回退
    'exact_result': '...',                # 精确查询的结果（如果有）
    'source': [...],                      # 查询的源节点
    # 在混合查询中还会包含：
    'sql_query_type': 'exact' | 'fuzzy', # SQL查询类型
    'fuzzy_fallback': True                # 是否使用了模糊查询回退
}
```

## 未来增强

可选的增强功能：
- SQL后处理验证：对生成的SQL进行二次校验和修改
- 规则配置化：支持通过配置文件自定义规则
- 规则学习：基于历史查询优化规则准确性
- 智能关键词提取：自动从问题中提取关键词用于模糊匹配
- 结果质量评分：对模糊查询结果进行相关性评分

