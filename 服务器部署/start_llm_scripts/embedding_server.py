#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Embedding 服务 - 使用 sentence-transformers 在 CPU 上运行
提供 OpenAI 兼容的 API
"""

from flask import Flask, request, jsonify
from sentence_transformers import SentenceTransformer
import logging
import sys
import os

# 强制使用 CPU
os.environ['CUDA_VISIBLE_DEVICES'] = ''

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/root/autodl-tmp/workspace/start_llm_scripts/logs/emb_server.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# 配置
MODEL_PATH = "/root/autodl-tmp/workspace/models/Qwen/Qwen3-Embedding-8B"
MODEL_NAME = "Qwen3-Embedding-8B"
PORT = 8002

# 加载模型
logger.info(f"正在加载模型: {MODEL_PATH}")
try:
    model = SentenceTransformer(MODEL_PATH, device='cpu')
    logger.info("模型加载完成")
except Exception as e:
    logger.error(f"模型加载失败: {e}")
    sys.exit(1)

@app.route('/v1/models', methods=['GET'])
def list_models():
    """列出模型"""
    return jsonify({
        "object": "list",
        "data": [{
            "id": MODEL_NAME,
            "object": "model",
            "created": 0,
            "owned_by": "qwen"
        }]
    })

@app.route('/v1/embeddings', methods=['POST'])
def embeddings():
    """生成嵌入向量"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({
                "error": {
                    "message": "Request body is required",
                    "type": "invalid_request_error",
                    "code": 400
                }
            }), 400
        
        input_text = data.get('input')
        if not input_text:
            return jsonify({
                "error": {
                    "message": "input is required",
                    "type": "invalid_request_error",
                    "code": 400
                }
            }), 400
        
        # 处理输入（支持字符串或列表）
        if isinstance(input_text, str):
            texts = [input_text]
        else:
            texts = input_text
        
        # 生成嵌入向量
        embeddings_list = model.encode(texts, convert_to_numpy=True)
        
        # 转换为列表格式
        if len(texts) == 1:
            embedding = embeddings_list[0].tolist()
            return jsonify({
                "object": "list",
                "data": [{
                    "object": "embedding",
                    "embedding": embedding,
                    "index": 0
                }],
                "model": MODEL_NAME,
                "usage": {
                    "prompt_tokens": 0,
                    "total_tokens": 0
                }
            })
        else:
            data_list = []
            for i, embedding in enumerate(embeddings_list):
                data_list.append({
                    "object": "embedding",
                    "embedding": embedding.tolist(),
                    "index": i
                })
            return jsonify({
                "object": "list",
                "data": data_list,
                "model": MODEL_NAME,
                "usage": {
                    "prompt_tokens": 0,
                    "total_tokens": 0
                }
            })
    except Exception as e:
        logger.error(f"生成嵌入向量失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({
            "error": {
                "message": str(e),
                "type": "server_error",
                "code": 500
            }
        }), 500

@app.route('/health', methods=['GET'])
def health():
    """健康检查"""
    return jsonify({"status": "ok", "service": "embedding-server"})

if __name__ == '__main__':
    logger.info(f"启动 Embedding 服务，端口: {PORT}")
    logger.info(f"模型: {MODEL_NAME}")
    logger.info("运行设备: CPU")
    app.run(host='0.0.0.0', port=PORT, threaded=True)