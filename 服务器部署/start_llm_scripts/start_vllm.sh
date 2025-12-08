#!/bin/bash

# vLLM 启动脚本 - Qwen3-4B 和 Qwen3-Embedding-8B
# 使用环境: conda vllm, PyTorch 2.5.1, Python 3.12, CUDA 12.4, RTX 4090 (24GB)

# 模型路径配置
LLM_MODEL="/root/autodl-tmp/workspace/models/Qwen/Qwen3-4B"
EMB_MODEL="/root/autodl-tmp/workspace/models/Qwen/Qwen3-Embedding-8B"

# 模型名称配置（用于 API 调用）
LLM_MODEL_NAME="Qwen3-4B"
EMB_MODEL_NAME="Qwen3-Embedding-8B"

# 服务端口配置（修正：避免端口冲突）
LLM_PORT=8001      # LLM 服务内部端口
EMB_PORT=8002      # Embedding 服务内部端口
PROXY_PORT=8000    # 统一对外端口（代理服务）

# 脚本目录
SCRIPT_DIR="/root/autodl-tmp/workspace/start_llm_scripts"
LOG_DIR="$SCRIPT_DIR/logs"
PROXY_SCRIPT="$SCRIPT_DIR/proxy_server.py"

mkdir -p "$LOG_DIR"

# 激活 conda 环境
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate vllm

# 检查模型路径是否存在
if [ ! -d "$LLM_MODEL" ]; then
    echo "错误: LLM 模型路径不存在: $LLM_MODEL"
    exit 1
fi

if [ ! -d "$EMB_MODEL" ]; then
    echo "错误: Embedding 模型路径不存在: $EMB_MODEL"
    exit 1
fi

# 函数：启动 LLM 模型服务
start_llm() {
    echo "正在启动 Qwen3-4B LLM 模型服务..."
    echo "内部端口: $LLM_PORT"
    echo "模型路径: $LLM_MODEL"
    echo "模型名称: $LLM_MODEL_NAME"
    
    python -m vllm.entrypoints.openai.api_server \
        --model "$LLM_MODEL" \
        --port $LLM_PORT \
        --host 0.0.0.0 \
        --tensor-parallel-size 1 \
        --gpu-memory-utilization 0.9 \
        --max-model-len 8192 \
        --trust-remote-code \
        --served-model-name Qwen3-4B \
        > "$LOG_DIR/llm_server.log" 2>&1 &
    
    LLM_PID=$!
    echo $LLM_PID > "$LOG_DIR/llm_server.pid"
    echo "LLM 服务已启动，PID: $LLM_PID"
    echo "日志文件: $LOG_DIR/llm_server.log"
}

# 函数：启动 Embedding 模型服务（CPU - 使用 sentence-transformers）
start_embedding() {
    echo "正在启动 Qwen3-Embedding-8B Embedding 模型服务..."
    echo "内部端口: $EMB_PORT"
    echo "模型路径: $EMB_MODEL"
    echo "模型名称: $EMB_MODEL_NAME"
    echo "运行设备: CPU (使用 sentence-transformers)"
    
    # 使用独立的 Python 脚本运行 Embedding 服务
    EMB_SCRIPT="$SCRIPT_DIR/embedding_server.py"
    
    if [ ! -f "$EMB_SCRIPT" ]; then
        echo "错误: Embedding 服务脚本不存在: $EMB_SCRIPT"
        return 1
    fi
    
    # 检查是否需要安装依赖
    python -c "import sentence_transformers" 2>/dev/null
    if [ $? -ne 0 ]; then
        echo "正在安装 sentence-transformers..."
        pip install sentence-transformers flask > "$LOG_DIR/emb_install.log" 2>&1
    fi
    
    python "$EMB_SCRIPT" > "$LOG_DIR/emb_server.log" 2>&1 &
    
    EMB_PID=$!
    echo $EMB_PID > "$LOG_DIR/emb_server.pid"
    echo "Embedding 服务已启动，PID: $EMB_PID"
    echo "日志文件: $LOG_DIR/emb_server.log"
}

# 函数：启动代理服务
start_proxy() {
    echo "正在启动代理服务..."
    echo "统一对外端口: $PROXY_PORT"
    
    if [ ! -f "$PROXY_SCRIPT" ]; then
        echo "错误: 代理脚本不存在: $PROXY_SCRIPT"
        return 1
    fi
    
    # 检查是否需要安装 Flask
    python -c "import flask" 2>/dev/null
    if [ $? -ne 0 ]; then
        echo "正在安装 Flask..."
        pip install flask requests > "$LOG_DIR/proxy_install.log" 2>&1
    fi
    
    # 更新代理脚本中的端口配置
    sed -i "s|LLM_SERVICE_URL = \"http://localhost:[0-9]*\"|LLM_SERVICE_URL = \"http://localhost:$LLM_PORT\"|" "$PROXY_SCRIPT"
    sed -i "s|EMB_SERVICE_URL = \"http://localhost:[0-9]*\"|EMB_SERVICE_URL = \"http://localhost:$EMB_PORT\"|" "$PROXY_SCRIPT"
    sed -i "s|PROXY_PORT = [0-9]*|PROXY_PORT = $PROXY_PORT|" "$PROXY_SCRIPT"
    
    python "$PROXY_SCRIPT" > "$LOG_DIR/proxy_server.log" 2>&1 &
    
    PROXY_PID=$!
    echo $PROXY_PID > "$LOG_DIR/proxy_server.pid"
    echo "代理服务已启动，PID: $PROXY_PID"
    echo "日志文件: $LOG_DIR/proxy_server.log"
}

# 函数：停止服务
stop_services() {
    echo "正在停止服务..."
    
    # 停止代理服务
    if [ -f "$LOG_DIR/proxy_server.pid" ]; then
        PROXY_PID=$(cat "$LOG_DIR/proxy_server.pid")
        if ps -p $PROXY_PID > /dev/null 2>&1; then
            kill $PROXY_PID
            echo "已停止代理服务 (PID: $PROXY_PID)"
        fi
        rm -f "$LOG_DIR/proxy_server.pid"
    fi
    
    # 停止 LLM 服务
    if [ -f "$LOG_DIR/llm_server.pid" ]; then
        LLM_PID=$(cat "$LOG_DIR/llm_server.pid")
        if ps -p $LLM_PID > /dev/null 2>&1; then
            kill $LLM_PID
            echo "已停止 LLM 服务 (PID: $LLM_PID)"
        fi
        rm -f "$LOG_DIR/llm_server.pid"
    fi
    
    # 停止 Embedding 服务
    if [ -f "$LOG_DIR/emb_server.pid" ]; then
        EMB_PID=$(cat "$LOG_DIR/emb_server.pid")
        if ps -p $EMB_PID > /dev/null 2>&1; then
            kill $EMB_PID
            echo "已停止 Embedding 服务 (PID: $EMB_PID)"
        fi
        rm -f "$LOG_DIR/emb_server.pid"
    fi
    
    # 清理可能残留的进程
    pkill -f "vllm.entrypoints.openai.api_server.*$LLM_MODEL" 2>/dev/null
    pkill -f "vllm.entrypoints.openai.api_server.*$EMB_MODEL" 2>/dev/null
    pkill -f "proxy_server.py" 2>/dev/null
    
    echo "服务已停止"
}

# 函数：检查服务状态
check_status() {
    echo "检查服务状态..."
    
    if [ -f "$LOG_DIR/llm_server.pid" ]; then
        LLM_PID=$(cat "$LOG_DIR/llm_server.pid")
        if ps -p $LLM_PID > /dev/null 2>&1; then
            echo "✅ LLM 服务运行中 (PID: $LLM_PID, 内部端口: $LLM_PORT, 模型: $LLM_MODEL_NAME)"
        else
            echo "❌ LLM 服务未运行"
        fi
    else
        echo "❌ LLM 服务未启动"
    fi
    
    if [ -f "$LOG_DIR/emb_server.pid" ]; then
        EMB_PID=$(cat "$LOG_DIR/emb_server.pid")
        if ps -p $EMB_PID > /dev/null 2>&1; then
            echo "✅ Embedding 服务运行中 (PID: $EMB_PID, 内部端口: $EMB_PORT, 模型: $EMB_MODEL_NAME)"
        else
            echo "❌ Embedding 服务未运行"
        fi
    else
        echo "❌ Embedding 服务未启动"
    fi
    
    if [ -f "$LOG_DIR/proxy_server.pid" ]; then
        PROXY_PID=$(cat "$LOG_DIR/proxy_server.pid")
        if ps -p $PROXY_PID > /dev/null 2>&1; then
            echo "✅ 代理服务运行中 (PID: $PROXY_PID, 统一端口: $PROXY_PORT)"
        else
            echo "❌ 代理服务未运行"
        fi
    else
        echo "❌ 代理服务未启动"
    fi
}

# 主逻辑
case "$1" in
    start)
        start_llm
        sleep 5  # 等待 LLM 服务启动
        start_embedding
        sleep 5  # 等待 Embedding 服务启动
        start_proxy
        sleep 3
        check_status
        echo ""
        echo "=========================================="
        echo "服务启动完成！"
        echo "统一 API 地址: http://localhost:$PROXY_PORT/v1"
        echo "  - Chat: http://localhost:$PROXY_PORT/v1/chat/completions"
        echo "  - Embeddings: http://localhost:$PROXY_PORT/v1/embeddings"
        echo "  - Models: http://localhost:$PROXY_PORT/v1/models"
        echo ""
        echo "模型名称:"
        echo "  - LLM: $LLM_MODEL_NAME"
        echo "  - Embedding: $EMB_MODEL_NAME"
        echo ""
        echo "查看日志: tail -f $LOG_DIR/*.log"
        echo "=========================================="
        ;;
    stop)
        stop_services
        ;;
    restart)
        stop_services
        sleep 2
        start_llm
        sleep 5
        start_embedding
        sleep 5
        start_proxy
        sleep 3
        check_status
        ;;
    status)
        check_status
        ;;
    *)
        echo "用法: $0 {start|stop|restart|status}"
        echo ""
        echo "命令说明:"
        echo "  start   - 启动 LLM、Embedding 和代理服务"
        echo "  stop    - 停止所有服务"
        echo "  restart - 重启所有服务"
        echo "  status  - 查看服务状态"
        exit 1
        ;;
esac