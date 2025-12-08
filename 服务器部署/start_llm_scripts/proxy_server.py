#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vLLM 统一代理服务器 - OpenAI 兼容 API
将 LLM 和 Embedding 服务的请求统一到一个端口，完全兼容 OpenAI API 格式
"""

from flask import Flask, request, Response, jsonify
import requests
import logging
import sys

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/root/autodl-tmp/workspace/start_llm_scripts/logs/proxy.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# 后端服务配置
LLM_SERVICE_URL = "http://localhost:8001"  # LLM 服务内部端口
EMB_SERVICE_URL = "http://localhost:8002"  # Embedding 服务内部端口
PROXY_PORT = 8000  # 统一对外端口

# 健康检查端点
@app.route('/health', methods=['GET'])
def health():
    """健康检查"""
    return jsonify({"status": "ok", "service": "vllm-proxy"})

@app.route('/v1/models', methods=['GET'])
def list_models():
    """列出所有模型 - OpenAI 兼容"""
    try:
        models = []
        
        # 尝试从 LLM 服务获取模型列表
        try:
            llm_response = requests.get(f"{LLM_SERVICE_URL}/v1/models", timeout=5)
            if llm_response.status_code == 200:
                llm_data = llm_response.json()
                models.extend(llm_data.get('data', []))
        except Exception as e:
            logger.warning(f"无法从 LLM 服务获取模型列表: {e}")
        
        # 尝试从 Embedding 服务获取模型列表
        try:
            emb_response = requests.get(f"{EMB_SERVICE_URL}/v1/models", timeout=5)
            if emb_response.status_code == 200:
                emb_data = emb_response.json()
                emb_models = emb_data.get('data', [])
                # 避免重复添加相同的模型
                existing_ids = {m.get('id') for m in models}
                for model in emb_models:
                    if model.get('id') not in existing_ids:
                        models.append(model)
        except Exception as e:
            logger.warning(f"无法从 Embedding 服务获取模型列表: {e}")
        
        # OpenAI 标准格式响应
        return jsonify({
            "object": "list",
            "data": models
        })
    except Exception as e:
        logger.error(f"获取模型列表失败: {e}")
        return jsonify({
            "error": {
                "message": str(e),
                "type": "server_error",
                "code": 500
            }
        }), 500

@app.route('/v1/embeddings', methods=['POST'])
def embeddings():
    """Embedding 请求转发 - OpenAI 兼容"""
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
        
        # 直接转发，不做任何模型名称映射
        logger.info(f"转发 Embedding 请求到 {EMB_SERVICE_URL}, 模型: {data.get('model', 'N/A')}")
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': request.headers.get('Authorization', ''),
        }
        
        response = requests.post(
            f"{EMB_SERVICE_URL}/v1/embeddings",
            json=data,
            headers=headers,
            timeout=300
        )
        
        return Response(
            response.content,
            status=response.status_code,
            headers={
                'Content-Type': 'application/json',
            }
        )
    except requests.exceptions.ConnectionError:
        logger.error(f"无法连接到 Embedding 服务: {EMB_SERVICE_URL}")
        return jsonify({
            "error": {
                "message": "Embedding service unavailable",
                "type": "server_error",
                "code": 503
            }
        }), 503
    except Exception as e:
        logger.error(f"Embedding 请求失败: {e}")
        return jsonify({
            "error": {
                "message": str(e),
                "type": "server_error",
                "code": 500
            }
        }), 500

@app.route('/v1/chat/completions', methods=['POST'])
def chat_completions():
    """Chat 请求转发 - OpenAI 兼容"""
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
        
        # 直接转发，不做任何模型名称映射
        logger.info(f"转发 Chat 请求到 {LLM_SERVICE_URL}, 模型: {data.get('model', 'N/A')}")
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': request.headers.get('Authorization', ''),
        }
        
        response = requests.post(
            f"{LLM_SERVICE_URL}/v1/chat/completions",
            json=data,
            headers=headers,
            timeout=300
        )
        
        return Response(
            response.content,
            status=response.status_code,
            headers={
                'Content-Type': 'application/json',
            }
        )
    except requests.exceptions.ConnectionError:
        logger.error(f"无法连接到 LLM 服务: {LLM_SERVICE_URL}")
        return jsonify({
            "error": {
                "message": "LLM service unavailable",
                "type": "server_error",
                "code": 503
            }
        }), 503
    except Exception as e:
        logger.error(f"Chat 请求失败: {e}")
        return jsonify({
            "error": {
                "message": str(e),
                "type": "server_error",
                "code": 500
            }
        }), 500

@app.route('/v1/completions', methods=['POST'])
def completions():
    """Completions 请求转发 - OpenAI 兼容"""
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
        
        logger.info(f"转发 Completions 请求到 {LLM_SERVICE_URL}, 模型: {data.get('model', 'N/A')}")
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': request.headers.get('Authorization', ''),
        }
        
        response = requests.post(
            f"{LLM_SERVICE_URL}/v1/completions",
            json=data,
            headers=headers,
            timeout=300
        )
        
        return Response(
            response.content,
            status=response.status_code,
            headers={
                'Content-Type': 'application/json',
            }
        )
    except requests.exceptions.ConnectionError:
        logger.error(f"无法连接到 LLM 服务: {LLM_SERVICE_URL}")
        return jsonify({
            "error": {
                "message": "LLM service unavailable",
                "type": "server_error",
                "code": 503
            }
        }), 503
    except Exception as e:
        logger.error(f"Completions 请求失败: {e}")
        return jsonify({
            "error": {
                "message": str(e),
                "type": "server_error",
                "code": 500
            }
        }), 500

# 通用代理：转发所有其他请求
@app.route('/<path:path>', methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'])
def proxy_all(path):
    """通用代理，转发所有其他请求"""
    try:
        # 判断路径，决定转发到哪个服务
        if 'embedding' in path.lower():
            target_url = f"{EMB_SERVICE_URL}/{path}"
        else:
            target_url = f"{LLM_SERVICE_URL}/{path}"
        
        logger.info(f"转发请求 {request.method} /{path} 到 {target_url}")
        
        # 准备请求数据
        request_data = None
        if request.method in ['POST', 'PUT', 'PATCH']:
            if request.is_json:
                request_data = request.get_json()
            else:
                request_data = request.get_data()
        
        # 转发请求，不做任何修改
        response = requests.request(
            method=request.method,
            url=target_url,
            headers={
                'Content-Type': request.headers.get('Content-Type', 'application/json'),
                'Authorization': request.headers.get('Authorization', ''),
            },
            json=request_data if isinstance(request_data, dict) else None,
            data=request_data if not isinstance(request_data, dict) else None,
            params=request.args,
            timeout=300,
            allow_redirects=False
        )
        
        return Response(
            response.content,
            status=response.status_code,
            headers={
                'Content-Type': response.headers.get('Content-Type', 'application/json'),
            }
        )
    except requests.exceptions.ConnectionError:
        logger.error(f"无法连接到后端服务")
        return jsonify({
            "error": {
                "message": "Backend service unavailable",
                "type": "server_error",
                "code": 503
            }
        }), 503
    except Exception as e:
        logger.error(f"代理请求失败: {e}")
        return jsonify({
            "error": {
                "message": str(e),
                "type": "server_error",
                "code": 500
            }
        }), 500

# CORS 支持（如果需要跨域访问）
@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,POST,PUT,DELETE,OPTIONS')
    return response

if __name__ == '__main__':
    logger.info(f"启动代理服务器，端口: {PROXY_PORT}")
    logger.info(f"LLM 服务: {LLM_SERVICE_URL}")
    logger.info(f"Embedding 服务: {EMB_SERVICE_URL}")
    logger.info("API 兼容 OpenAI 格式，直接转发请求（不做模型名称映射）")
    app.run(host='0.0.0.0', port=PROXY_PORT, threaded=True)