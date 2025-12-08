"""
MySQL SQL 查询引擎模块
使用 LlamaIndex 的 SQLTableRetrieverQueryEngine 实现自然语言转 SQL 查询
"""
from textwrap import dedent
from typing import List, Optional, Dict, Tuple, Any, Set, TypedDict
from sqlalchemy import Engine
from llama_index.core import SQLDatabase, VectorStoreIndex
from llama_index.core.objects import SQLTableNodeMapping, ObjectIndex, SQLTableSchema
from llama_index.core.indices.struct_store.sql_query import SQLTableRetrieverQueryEngine
from llama_index.core import PromptTemplate
from llama_index.core.prompts.prompt_type import PromptType
from loguru import logger

# 导入 MySQL 工具函数
from ai_yinji.mysql_utils import (
    create_sql_database,
    detect_tables_with_org_code,
    detect_status_fields,
    extract_engine_from_sqldatabase,
    ENTERPRISE_BASE_TABLE,
    ENTERPRISE_PROMISE_TABLE,
)


# ==================== 类型定义 ====================

class QueryResult(TypedDict, total=False):
    """查询结果类型"""
    answer: str
    query_type: str
    fallback_triggered: bool
    source: Optional[Any]
    exact_result: Optional[str]
    error: Optional[str]

# ==================== 常量定义 ====================

# 特殊作业表列表
SPECIAL_OPERATION_TABLES: Set[str] = {
    't_dhzy',         # 动火作业
    't_dlzy',         # 断路作业
    't_dtzy',         # 动土作业
    't_dzzy',         # 吊装作业
    't_gczy',         # 高处作业
    't_lsydzy',       # 临时用电
    't_mbcdzy',       # 盲板抽堵作业
    't_sxkjzy',       # 受限空间
    'v_work_warning', # 特殊作业超期报警
}

# 禁止使用type字段的表（type字段只存在于v_work表中）
FORBIDDEN_TYPE_FIELD_TABLES: Set[str] = {
    't_dzzy', 't_dhzy', 't_dlzy', 't_dtzy', 't_gczy',
    't_lsydzy', 't_mbcdzy', 't_sxkjzy'
}

# 注意：DELETE_STATUS_FIELDS 和 CHECK_STATUS_FIELDS 已移至 mysql_utils

# 日期模式识别关键词
DATE_PATTERNS: List[str] = ['年', '月', '日', '号']

# 空结果检测关键词
EMPTY_RESULT_KEYWORDS: List[str] = [
    '没有', '未找到', '无数据', '0条', '0 条', '0 条记录',
    'no result', 'no data', 'empty', 'not found',
    '无匹配', '找不到', '没有任何', '没有找到'
]

DEFAULT_TEXT_TO_SQL_PROMPT_TMPL_PREFIX = (
    "Given an input question, first create a syntactically correct {dialect} "
    "query to run, then look at the results of the query and return the answer. "
    "You can order the results by a relevant column to return the most "
    "interesting examples in the database.\n\n"
    "Never query for all the columns from a specific table, only ask for a "
    "few relevant columns given the question.\n\n"
    "**CRITICAL FIELD CONSTRAINT (MANDATORY):** "
    "**CORE PRINCIPLE: Each column must exist in its corresponding table.** "
    "You MUST use ONLY the column names that are explicitly listed in the schema "
    "description for each specific table. "
    "It is STRICTLY FORBIDDEN to use any column name that is not in the schema. "
    "If a column is not shown in the schema description of its corresponding table, "
    "it DOES NOT EXIST and must NOT be used. "
    "Using non-existent columns or columns from wrong tables will cause SQL execution "
    "to fail with errors. "
    "Before generating the SQL query, you MUST verify that: "
    "(1) every column name you intend to use appears in the schema description, "
    "(2) each column belongs to the correct table (columns must exist in their "
    "corresponding tables). "
    "If a required column does not exist in its table, remove it from your query "
    "and continue with the available columns. "
    "**IMPORTANT: After removing non-existent columns, you MUST execute the corrected "
    "SQL query and return the results. Do NOT stop execution or skip the query "
    "just because some columns were removed.** "
    "Pay strict attention to which column belongs to which table. "
    "When using columns from multiple tables, you MUST qualify column names with "
    "table names (e.g., table_name.column_name) or use correct table aliases. "

)
DEFAULT_TEXT_TO_SQL_PROMPT_TMPL_SUFFIX = (
    "You are required to use the following format, each taking one line:\n\n"
    "Question: Question here\n"
    "SQLQuery: SQL Query to run\n"
    "SQLResult: Result of the SQLQuery\n"
    "Answer: Final answer here\n\n"
    "Only use tables listed below.\n"
    "{schema}\n\n"
    "Question: {query_str}\n"
    "SQLQuery: "
)


# ==================== SQL 查询规则构建函数 ====================
# 注意：数据库连接和表信息查询函数已移至 mysql_utils 模块


def _build_custom_prompt(
    db_reader: SQLDatabase,
    available_tables: List[str],
) -> Optional[PromptTemplate]:
    """
    构建自定义Prompt模板
    
    Args:
        db_reader: SQLDatabase实例
        available_tables: 可用表列表（用于构建查询规则）
        
    Returns:
        PromptTemplate实例，如果构建失败则返回None
        
    Note:
        available_tables 会被传递给 build_sql_generation_rules 用于构建规则。
        虽然检索器可能只选择部分表进行查询，但规则中包含所有表的规则，
        以便在检索器选择不同表时都能正确应用相应的规则。
    """
    engine = extract_engine_from_sqldatabase(db_reader)
    if not engine:
        logger.warning("无法获取引擎，跳过规则构建")
        return None
    
    logger.debug(f"开始构建SQL查询规则，包含 {len(available_tables)} 张表")
    
    # 构建SQL生成规则
    rules_text = build_sql_generation_rules(engine, available_tables)
    if not rules_text:
        logger.warning("未能生成SQL查询规则")
        return None
    
    # 生成可用表名列表，用于在提示词中明确限制
    tables_list_str = ', '.join(f"`{table}`" for table in available_tables)
    # 添加base_t_enterprise_draft表（如果不在列表中）
    if ENTERPRISE_BASE_TABLE not in available_tables:
        tables_list_str += f', {ENTERPRISE_BASE_TABLE}'
    # 记录表名列表到日志，便于调试
    table_list_display = ', '.join(available_tables[:10])
    if len(available_tables) > 10:
        table_list_display += '...'
    logger.info(f"可用表列表（共 {len(available_tables)} 张）: {table_list_display}")
    
    custom_template = dedent(f"""{DEFAULT_TEXT_TO_SQL_PROMPT_TMPL_PREFIX}
            ===========================================
            **表名限制：**
            ===========================================
            - **只能使用以下几张表进行查询**：
            {tables_list_str}
            - 表检索器会根据查询自动选择相关表（通常是上述列表的子集），但你只能使用检索器提供的表
            - 如果在上述列表中找不到需要的表，应返回错误，而不是猜测或使用其他表名

            ===========================================
            **字段使用规则（强制性要求，违反将导致SQL执行失败）：**
            ===========================================
            
            ## 核心原则
            **字段必须在对应的表里存在，每个字段都属于特定的表，不能跨表使用字段。**
            
            ## SQL生成前的检查清单
            1. ✅ 查看schema描述，确认每个表有哪些字段
            2. ✅ **关键检查**：确认每个字段是否在其对应的表中存在（字段必须在对应表的schema中列出）
            3. ✅ 检查字段与表的对应关系：SELECT中使用字段时，确认该字段属于FROM/JOIN的表
            4. ✅ 如果某个字段不在对应表中，去掉该字段，使用其他可用字段生成SQL
            5. ✅ **必须返回查询结果**：即使去掉了一些字段，也要执行SQL并返回结果
            
            ## ⚠️ type字段使用规则（极其重要）
            
            ### type字段归属
            - **唯一来源**：`type` 字段**仅存在于** `v_work` 表中
            - **唯一用途**：`type` 字段**只能**在 `v_work` 表中使用
            
            ### 禁止使用type字段的表（快速参考）
            | 表名 | 表说明 | 使用字段 | zyjb含义 |
            |------|--------|---------|---------|
            | `t_dzzy` | 吊装作业 | `zyjb` | 1=一级, 2=二级, 3=三级 |
            | `t_dhzy` | 动火作业 | `zyjb` | 1=特级, 2=一级, 3=二级 |
            | `t_gczy` | 高处作业 | `zyjb` | 1=一级, 2=二级, 3=三级, 4=四级 |
            | 其他所有表 | - | 各自表的字段 | - |
            
            ### 决策流程
            ```
            需要查询作业类型？
            ├─ 是 → 使用 v_work 表的 type 字段
            └─ 否 → 需要查询作业级别？
                ├─ 查询 t_dzzy → 使用 zyjb 字段（不要用type）
                ├─ 查询 t_dhzy → 使用 zyjb 字段（不要用type）
                ├─ 查询 t_gczy → 使用 zyjb 字段（不要用type）
                └─ 其他表 → 使用各自表的字段（不要用type）
            ```
            
            ### 错误示例 ❌（严禁这样写，会导致执行失败）
            ```sql
            -- 错误：特殊作业表不能使用type字段
            SELECT * FROM t_dzzy WHERE type = 5;                    -- ❌ t_dzzy表没有type字段
            SELECT * FROM t_dhzy WHERE t_dhzy.type = 1;            -- ❌ t_dhzy表没有type字段
            SELECT * FROM t_gczy JOIN ... WHERE t_gczy.type = 4;  -- ❌ t_gczy表没有type字段
            ```
            
            ### 正确示例 ✅
            ```sql
            -- 正确：使用各自表的zyjb字段表示作业级别
            SELECT * FROM t_dzzy WHERE zyjb = 2;                  -- ✅ 二级吊装作业
            SELECT * FROM t_dhzy WHERE zyjb = 1;                  -- ✅ 特级动火作业
            SELECT * FROM t_gczy WHERE zyjb = 3;                 -- ✅ 三级高处作业
            
            -- 正确：需要使用type字段时，从v_work表查询
            SELECT * FROM v_work WHERE type = 5;                  -- ✅ 吊装作业（type=5）
            SELECT * FROM v_work WHERE type = 1;                 -- ✅ 动火作业（type=1）
            ```
            
            ### 关键记忆点
            - ❌ **绝对禁止**：在 `t_dzzy`、`t_dhzy`、`t_gczy` 等表中使用 `type` 字段
            - ✅ **正确做法**：查询特殊作业表时，使用各自表的 `zyjb` 字段表示作业级别
            - ✅ **使用type字段**：必须从 `v_work` 表查询或 JOIN `v_work` 表
            
            ## 其他特殊字段规则
            - `[企业126]` 等类似字样表示企业名称，对应 `base_t_enterprise_draft` 表的字段 `enterprise_name`
            - 风险等级字段为 `risk_grade`，对应 `enterprise_promise` 表的字段 `risk_grade`
            - 表`enterprise_promise`中，字段`org_code`会有多相同的值，使用时请去重
            - 表`base_t_warehouse_draft`中，字段`org_code`会有多相同的值，使用时请去重
            - 表`base_t_enterprise_draft`中，企业性质编码的数据，比如化工类，危化品存储、危化品生产等，对应字段`enterprise_nature_code`
            - 表`t_sxkjzy`就表示受限空间数据表，查询受限空间作业实施时不要使用其他表的字段来限定
            ===========================================
            **重要查询规则（必须严格遵循）：**
            ===========================================

            {rules_text}
            {DEFAULT_TEXT_TO_SQL_PROMPT_TMPL_SUFFIX}""")
    
    logger.info(f"已启用SQL查询规则（基于 {len(available_tables)} 张表的规则，已限制表名）")
    return PromptTemplate(template=custom_template, prompt_type=PromptType.TEXT_TO_SQL)


def _has_date_in_question(question: str) -> bool:
    """
    检测问题中是否包含日期信息
    
    Args:
        question: 问题文本
        
    Returns:
        是否包含日期
    """
    return any(pattern in question for pattern in DATE_PATTERNS)


def _build_org_code_association_rules(
    engine: Engine, 
    tables: List[str]
) -> List[str]:
    """构建企业编码关联规则"""
    rules = []
    tables_with_org_code = detect_tables_with_org_code(engine, tables)
    
    if tables_with_org_code:
        # 动态检测企业基础表的实际字段名
        delete_field, check_field = detect_status_fields(engine, ENTERPRISE_BASE_TABLE)
        
        rules.append("## 企业编码关联规则")
        rules.append(f"涉及以下表时必须与{ENTERPRISE_BASE_TABLE}表关联并验证数据有效性：")
        rules.extend(f"  - {table}" for table in tables_with_org_code)
        rules.append(f"\n关联条件和过滤（示例，需根据实际查询的表调整）：")
        rules.append(
            f"  JOIN {ENTERPRISE_BASE_TABLE} ON <your_table>.org_code = "
            f"{ENTERPRISE_BASE_TABLE}.org_code"
        )
        
        # 使用动态检测的字段名
        if delete_field and check_field:
            rules.append(
                f"  WHERE {ENTERPRISE_BASE_TABLE}.{delete_field} = 0 AND "
                f"{ENTERPRISE_BASE_TABLE}.{check_field} = 2"
            )
        else:
            # 如果检测不到字段，提供通用示例但不硬编码字段名
            rules.append(
                f"  WHERE {ENTERPRISE_BASE_TABLE}.<删除状态字段> = 0 AND "
                f"{ENTERPRISE_BASE_TABLE}.<审核状态字段> = 2"
            )
            rules.append("  注意：删除状态字段可能是 delete_status 或 delete_mark，审核状态字段可能是 check_status、audit_status 或 approve_status，请根据实际表结构使用正确的字段名")
        
        rules.append("")
    
    return rules


def _build_data_validity_rules(engine: Engine, tables: List[str]) -> List[str]:
    """构建数据有效性规则"""
    rules = ["## 主表数据有效性规则"]
    rules.append("查询数据表（enterprise_promise除外）时，需确保数据为有效数据：")
    
    status_mappings = []
    special_status_mappings = []  # 单独列出特殊作业表
    
    for table_name in tables:
        if table_name == ENTERPRISE_PROMISE_TABLE:
            continue
        delete_field, check_field = detect_status_fields(engine, table_name)
        if delete_field and check_field:
            mapping = f"  - {table_name}: {delete_field}=0, {check_field}=2"
            if table_name in SPECIAL_OPERATION_TABLES:
                special_status_mappings.append(mapping)
            else:
                status_mappings.append(mapping)
    
    if special_status_mappings:
        rules.append("\n**特殊作业表状态字段要求（重要）：**")
        rules.append("以下特殊作业表必须使用各自实际的字段名，不要使用通用的 delete_status：")
        rules.extend(special_status_mappings)
        rules.append("")
    
    if status_mappings:
        rules.append("\n其他表状态字段要求：")
        rules.extend(status_mappings)
        rules.append("")
    
    return rules


def _build_special_operation_rules(tables: List[str]) -> List[str]:
    """构建特殊作业时间范围规则"""
    rules = []
    special_tables_in_scope = [t for t in tables if t in SPECIAL_OPERATION_TABLES]
    
    if special_tables_in_scope:
        rules.append("## 特殊作业时间范围规则")
        rules.append("特殊作业的时间范围由两个阶段共同构成：")
        rules.append(
            "\n**计划阶段**：作业计划开始时间（start_time）至"
            "作业计划结束时间（end_time）"
        )
        rules.append(
            "**实施阶段**：作业实施开始时间（zysskssj）至"
            "作业实施结束时间（zyssjssj）"
        )
        rules.append(f"\n涉及的特殊作业表：{', '.join(special_tables_in_scope)}")
        rules.append("")
    
    return rules


def build_sql_generation_rules(engine: Engine, tables: List[str]) -> str:
    """
    构建SQL生成规则文本
    
    Args:
        engine: SQLAlchemy引擎
        tables: 表名列表
        
    Returns:
        规则文本
    """
    rules = []
    
    # 1. 企业编码关联规则
    rules.extend(_build_org_code_association_rules(engine, tables))
    
    # 2. 主表数据有效性规则
    rules.extend(_build_data_validity_rules(engine, tables))
    
    # 3. 特殊作业时间范围规则
    rules.extend(_build_special_operation_rules(tables))
    
    return "\n".join(rules) if rules else ""


def _create_table_schemas(tables: List[str]) -> List[SQLTableSchema]:
    """创建 SQLTableSchema 对象列表"""
    return [SQLTableSchema(table_name=table_name) for table_name in tables]


def create_sql_query_engine(
    tables: Optional[List[str]] = None,
    synthesize_response: bool = True,
    sample_rows_in_table_info: int = 3,
    question: Optional[str] = None,
    enable_query_rules: bool = True,
    similarity_top_k: int = 3,
) -> SQLTableRetrieverQueryEngine:
    """
    创建 SQLTableRetrieverQueryEngine，初始化SQL查询引擎
    
    数据库连接参数（host, port, database, user, password）将从配置文件中读取
    
    Args:
        tables: 要查询的表列表，None表示所有表
        synthesize_response: 是否生成自然语言回复
        sample_rows_in_table_info: 表信息中包含的样本行数
        question: 问题文本（用于表检索），如果为None则表检索将失败
        enable_query_rules: 是否启用查询规则（企业编码关联、状态过滤等）
        similarity_top_k: 检索器返回的最相关表数量，默认3
        
    Returns:
        SQLTableRetrieverQueryEngine 实例
        
    Raises:
        ValueError: 当没有可用表或question为None时
    """
    # 创建数据库连接（从配置文件读取连接参数）
    db_reader, available_tables = create_sql_database(
        tables=tables,
        sample_rows_in_table_info=sample_rows_in_table_info
    )
    
    if not available_tables:
        raise ValueError("没有可用的表进行查询")
    
    logger.info(f"创建 SQL 查询引擎，可用表: {len(available_tables)}")
    
    # 创建表模式对象列表
    table_schema_objs = _create_table_schemas(available_tables)
    
    # 创建表节点映射和对象索引
    table_node_mapping = SQLTableNodeMapping(db_reader)
    obj_index = ObjectIndex.from_objects(
        table_schema_objs,
        table_node_mapping,
        VectorStoreIndex
    )
    
    # 创建表检索器并包装以记录日志
    base_retriever = obj_index.as_retriever(similarity_top_k=similarity_top_k)
    
    # 检查 question 参数，表检索需要有效的问题文本
    if question is None:
        raise ValueError("question 参数不能为 None，表检索需要有效的问题文本")
    
    # 执行表检索
    retrieved_items = base_retriever.retrieve(question)
    retrieved_table_names: List[str] = [item.table_name for item in retrieved_items]
    
    # 记录检索结果
    table_display = ', '.join(retrieved_table_names[:5])
    if len(retrieved_table_names) > 5:
        table_display += '...'
    logger.info(
        f"表检索完成: 从 {len(available_tables)} 张表中检索到 {len(retrieved_table_names)} 张相关表: {table_display}"
    )
    
    # 构建自定义提示词（如果启用规则）
    text_to_sql_prompt = None
    if enable_query_rules:
        text_to_sql_prompt = _build_custom_prompt(db_reader, retrieved_table_names)
        if text_to_sql_prompt:
            logger.debug("已构建自定义SQL查询规则提示词")
    # 创建 SQLTableRetrieverQueryEngine
    query_engine = SQLTableRetrieverQueryEngine(
        sql_database=db_reader,
        table_retriever=base_retriever,
        synthesize_response=synthesize_response,
        text_to_sql_prompt=text_to_sql_prompt,
        verbose=True
    )
    
    logger.info("SQL 查询引擎创建成功")
    return query_engine


def check_query_results(response: Any, min_results: int = 1) -> bool:
    """
    检查查询结果是否需要回退到模糊查询
    
    Args:
        response: 查询响应对象
        min_results: 最少结果数量阈值
        
    Returns:
        True表示需要模糊查询回退，False表示结果充足
    """
    import re
    
    # 检查响应文本
    response_text = str(response).lower().strip()
    
    # 检查是否包含空结果关键词
    if any(keyword in response_text for keyword in EMPTY_RESULT_KEYWORDS):
        logger.info("检测到空结果关键词，需要模糊查询回退")
        return True
    
    # 检查是否结果为纯数字0（如"0"、"0家"、"0条"等）
    # 匹配模式：开头是0，后面可能跟着单位（家、条、个、项等）或标点
    zero_pattern = r'^0\s*(家|条|个|项|次|笔|件|种|类|家|个|条记录)?\s*[。，,.]?\s*$'
    if re.match(zero_pattern, response_text):
        logger.info("检测到结果为0，需要模糊查询回退")
        return True
    
    # 尝试从文本中提取数字，如果提取到的数字是0，也需要模糊查询
    # 匹配类似"0家"、"0 家"、"共0家"等模式
    number_match = re.search(r'(\d+)\s*(家|条|个|项|次|笔|件|种|类|条记录)', response_text)
    if number_match:
        number = int(number_match.group(1))
        if number == 0:
            logger.info(f"从文本中提取到数字0，需要模糊查询回退")
            return True
    
    # 尝试检查结果数量
    try:
        if hasattr(response, 'metadata'):
            metadata = response.metadata
            # 检查 metadata 是否为字典类型
            if isinstance(metadata, dict):
                # 尝试从 result 字段获取结果列表，默认为空列表
                result_data = metadata.get('result', [])
                # 确保 result 是列表类型，否则无法获取长度
                if isinstance(result_data, list):
                    result_count = len(result_data)
                    if result_count < min_results:
                        logger.info(f"结果数量 ({result_count}) 低于阈值 ({min_results})，需要模糊查询")
                        return True
                else:
                    # result 不是列表类型，记录调试信息
                    logger.debug(f"metadata.result 不是列表类型，类型为: {type(result_data)}")
            else:
                logger.debug(f"metadata 不是字典类型，类型为: {type(metadata)}")
    except Exception as e:
        logger.debug(f"无法从元数据获取结果数量: {e}")
    
    return False  # 不需要回退


def _validate_and_fix_sql(sql: str) -> str:
    """
    验证并修复 SQL 中的错误字段使用（特别是 type 字段）
    
    注意：此函数目前未被使用，保留作为未来扩展或调试工具。
    如果需要，可以在SQL执行前调用此函数进行验证。
    
    Args:
        sql: 原始 SQL 语句
        
    Returns:
        修复后的 SQL 语句（目前仅检测，不实际修复）
    """
    import re
    
    # 使用常量：不允许使用 type 字段的表
    forbidden_tables = FORBIDDEN_TYPE_FIELD_TABLES
    
    fixed_sql = sql
    issues_found = []
    
    for table in forbidden_tables:
        # 匹配类似 t_dzzy.type, table.type 等模式
        patterns = [
            rf'\b{re.escape(table)}\.type\s*=',  # t_dzzy.type =
            rf'\b{re.escape(table)}\.type\s*!=',  # t_dzzy.type !=
            rf'\b{re.escape(table)}\.type\s*<>', # t_dzzy.type <>
            rf'\btype\s*=\s*\d+\s+AND\s+.*\b{re.escape(table)}\b',  # type = 5 AND ... t_dzzy
            rf'WHERE\s+type\s*=\s*\d+.*\b{re.escape(table)}\b',  # WHERE type = 5 ... t_dzzy
        ]
        
        for pattern in patterns:
            if re.search(pattern, fixed_sql, re.IGNORECASE):
                issues_found.append(f"{table} 表中使用了 type 字段")
                # 移除错误的 type 条件
                # 注意：这是一个简化的修复，实际可能需要更复杂的 SQL 解析
                logger.warning(f"检测到错误的 type 字段使用: {table}.type，尝试修复")
    
    if issues_found:
        logger.warning(f"SQL 验证发现问题: {', '.join(issues_found)}")
        logger.debug(f"原始 SQL: {sql}")
        logger.debug(f"修复后 SQL: {fixed_sql}")
    
    return fixed_sql


def _build_enhanced_question(question: str) -> str:
    """
    构建增强的问题（添加模糊查询提示和日期条件强调）
    
    Args:
        question: 原始问题
        
    Returns:
        增强后的问题
    """
    has_date = _has_date_in_question(question)
    
    if has_date:
        return (
            f"{question}\n\n注意：\n"
            "1. 使用模糊匹配（LIKE '%关键词%'）来查找相关结果（仅适用于字符串字段）\n"
            "2. **必须保留日期条件**：问题中包含日期，必须在WHERE子句中添加日期过滤条件"
            "（DATE(create_date) = '日期'）\n"
            "3. 日期条件与其他条件之间使用AND连接"
        )
    else:
        return f"{question}\n\n注意：使用模糊匹配（LIKE '%关键词%'）来查找相关结果（仅适用于字符串字段）。"


def _execute_fuzzy_query(
    question: str,
    exact_answer: str,
    tables: Optional[List[str]],
    similarity_top_k: int = 3,
) -> QueryResult:
    """
    执行模糊查询
    
    数据库连接参数将从配置文件中读取
    
    Args:
        question: 原始问题
        exact_answer: 精确查询的结果
        tables: 表列表
        similarity_top_k: 检索器返回的最相关表数量
        
    Returns:
        查询结果
    """
    logger.info("精确查询无结果或结果不足，切换到模糊查询")
    
    # 创建模糊查询引擎（从配置文件读取连接参数）
    fuzzy_engine = create_sql_query_engine(
        tables=tables,
        question=question,
        enable_query_rules=True,
        similarity_top_k=similarity_top_k,
    )
    
    # 构建增强的问题
    enhanced_question = _build_enhanced_question(question)
    
    # 执行模糊查询
    fuzzy_response = fuzzy_engine.query(enhanced_question)
    fuzzy_answer = str(fuzzy_response)
    
    logger.info("模糊查询完成")
    return QueryResult(
        answer=fuzzy_answer,
        query_type='fuzzy',
        fallback_triggered=True,
        exact_result=exact_answer,
        source=getattr(fuzzy_response, 'source_nodes', None)
    )




def query_from_mysql(
    question: str,
    tables: Optional[List[str]] = None,
    enable_fuzzy_fallback: bool = True,
    min_results_threshold: int = 1,
    similarity_top_k: int = 3,
) -> QueryResult:
    """
    带模糊查询回退的MySQL查询(主入口)
    
    数据库连接参数（host, port, database, user, password）将从配置文件中读取
    
    Args:
        question: 自然语言问题
        tables: 要查询的表列表
        enable_fuzzy_fallback: 是否启用模糊查询回退
        min_results_threshold: 触发模糊查询的最小结果数
        similarity_top_k: 检索器返回的最相关表数量，默认3
        
    Returns:
        QueryResult: 包含答案、查询方式、SQL等信息的字典
        
    Raises:
        ValueError: 当问题为空或数据库连接失败时
        Exception: 查询过程中的其他错误
    """
    if not question or not question.strip():
        raise ValueError("问题不能为空")
    
    try:
        # 1. 创建精确查询引擎（从配置文件读取连接参数）
        logger.info(f"执行查询（精确模式）: {question}")
        exact_engine = create_sql_query_engine(
            tables=tables,
            question=question,
            enable_query_rules=True,
            similarity_top_k=similarity_top_k,
        )
        # table_count_info = len(tables) if tables else '全部'
        # logger.info(f"MySQL 查询引擎初始化完成，表数量: {table_count_info}")
        
        # 2. 执行精确查询
        exact_response = exact_engine.query(question)
        exact_answer = str(exact_response)
        logger.info(f"精确查询完成，答案: {exact_answer},长度: {len(exact_answer)} 字符")
        
        # 3. 检查结果是否需要模糊查询回退
        need_fallback = (
            enable_fuzzy_fallback and 
            check_query_results(exact_response, min_results_threshold)
        )
        
        # 4. 如果不需要回退，直接返回精确查询结果
        if not need_fallback:
            logger.info("精确查询成功，返回结果")
            return QueryResult(
                answer=exact_answer,
                query_type='exact',
                fallback_triggered=False,
                source=getattr(exact_response, 'source_nodes', None)
            )
        
        # 5. 需要回退，创建模糊查询引擎并重新查询
        return _execute_fuzzy_query(
            question=question,
            exact_answer=exact_answer,
            tables=tables,
            similarity_top_k=similarity_top_k,
        )
        
    except Exception as e:
        logger.error(f"查询失败: {e}")
        raise


def query_mysql_with_nl(
    question: str,
    tables: Optional[List[str]] = None,
    similarity_top_k: int = 3,
) -> Dict[str, Any]:
    """
    使用自然语言查询 MySQL 数据库
    
    数据库连接参数（host, port, database, user, password）将从配置文件中读取
    
    Args:
        question: 自然语言问题
        tables: 要查询的表列表
        similarity_top_k: 检索器返回的最相关表数量，默认3
        
    Returns:
        dict: 包含答案、SQL 查询和额外元数据
    """
    query_engine = create_sql_query_engine(
        tables=tables,
        question=question,
        similarity_top_k=similarity_top_k,
    )
    
    logger.info(f"执行查询: {question}")
    response = query_engine.query(question)
    
    return {
        'answer': str(response),
        'source': getattr(response, 'source_nodes', None),
    }

 

