#!/usr/bin/env python3
"""
轻量级本地HTTP服务器
监听 /api/tasks 端点，提供任务列表的增删改查功能
支持CORS跨域和JSON响应
"""

import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime

# 内存中的任务存储
tasks = {}
task_id_counter = 1


class TaskHandler(BaseHTTPRequestHandler):
    """处理 /api/tasks 端点的HTTP请求"""

    def _set_cors_headers(self):
        """设置CORS跨域头部"""
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.send_header('Access-Control-Max-Age', '86400')

    def _send_json_response(self, status_code, data):
        """发送JSON响应"""
        self.send_response(status_code)
        self._set_cors_headers()
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False, indent=2).encode('utf-8'))

    def _read_json_body(self):
        """读取请求体中的JSON数据"""
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length == 0:
            return None
        body = self.rfile.read(content_length)
        try:
            return json.loads(body.decode('utf-8'))
        except json.JSONDecodeError:
            return None

    def do_OPTIONS(self):
        """处理OPTIONS预检请求（CORS）"""
        self.send_response(200)
        self._set_cors_headers()
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_GET(self):
        """处理GET请求 - 获取任务列表或单个任务"""
        parsed_path = urlparse(self.path)

        if parsed_path.path == '/api/tasks' or parsed_path.path == '/api/tasks/':
            # 获取所有任务
            query_params = parse_qs(parsed_path.query)

            # 支持简单的过滤功能
            filtered_tasks = list(tasks.values())

            # 按状态过滤
            if 'status' in query_params:
                status_filter = query_params['status'][0]
                filtered_tasks = [t for t in filtered_tasks if t.get('status') == status_filter]

            self._send_json_response(200, {
                'success': True,
                'count': len(filtered_tasks),
                'tasks': filtered_tasks
            })

        elif parsed_path.path.startswith('/api/tasks/'):
            # 获取单个任务
            try:
                task_id = int(parsed_path.path.split('/')[-1])
                if task_id in tasks:
                    self._send_json_response(200, {
                        'success': True,
                        'task': tasks[task_id]
                    })
                else:
                    self._send_json_response(404, {
                        'success': False,
                        'error': f'任务 ID {task_id} 不存在'
                    })
            except ValueError:
                self._send_json_response(400, {
                    'success': False,
                    'error': '无效的任务ID'
                })
        else:
            self._send_json_response(404, {
                'success': False,
                'error': '端点不存在'
            })

    def do_POST(self):
        """处理POST请求 - 创建新任务"""
        global task_id_counter

        parsed_path = urlparse(self.path)

        if parsed_path.path != '/api/tasks' and parsed_path.path != '/api/tasks/':
            self._send_json_response(404, {
                'success': False,
                'error': '端点不存在'
            })
            return

        body = self._read_json_body()
        if not body:
            self._send_json_response(400, {
                'success': False,
                'error': '请求体不能为空或格式错误'
            })
            return

        # 验证必填字段
        if 'title' not in body or not body['title']:
            self._send_json_response(400, {
                'success': False,
                'error': '标题（title）是必填字段'
            })
            return

        # 创建新任务
        task = {
            'id': task_id_counter,
            'title': body['title'],
            'description': body.get('description', ''),
            'status': body.get('status', 'pending'),
            'priority': body.get('priority', 'medium'),
            'created_at': datetime.now().isoformat(),
            'updated_at': datetime.now().isoformat()
        }

        tasks[task_id_counter] = task
        task_id_counter += 1

        self._send_json_response(201, {
            'success': True,
            'message': '任务创建成功',
            'task': task
        })

    def do_PUT(self):
        """处理PUT请求 - 更新任务"""
        parsed_path = urlparse(self.path)

        if not parsed_path.path.startswith('/api/tasks/'):
            self._send_json_response(400, {
                'success': False,
                'error': '更新任务需要提供任务ID：/api/tasks/{id}'
            })
            return

        try:
            task_id = int(parsed_path.path.split('/')[-1])
        except ValueError:
            self._send_json_response(400, {
                'success': False,
                'error': '无效的任务ID'
            })
            return

        if task_id not in tasks:
            self._send_json_response(404, {
                'success': False,
                'error': f'任务 ID {task_id} 不存在'
            })
            return

        body = self._read_json_body()
        if not body:
            self._send_json_response(400, {
                'success': False,
                'error': '请求体不能为空或格式错误'
            })
            return

        # 更新任务字段
        task = tasks[task_id]
        if 'title' in body:
            task['title'] = body['title']
        if 'description' in body:
            task['description'] = body['description']
        if 'status' in body:
            task['status'] = body['status']
        if 'priority' in body:
            task['priority'] = body['priority']

        task['updated_at'] = datetime.now().isoformat()
        tasks[task_id] = task

        self._send_json_response(200, {
            'success': True,
            'message': '任务更新成功',
            'task': task
        })

    def do_DELETE(self):
        """处理DELETE请求 - 删除任务"""
        parsed_path = urlparse(self.path)

        if not parsed_path.path.startswith('/api/tasks/'):
            self._send_json_response(400, {
                'success': False,
                'error': '删除任务需要提供任务ID：/api/tasks/{id}'
            })
            return

        try:
            task_id = int(parsed_path.path.split('/')[-1])
        except ValueError:
            self._send_json_response(400, {
                'success': False,
                'error': '无效的任务ID'
            })
            return

        if task_id not in tasks:
            self._send_json_response(404, {
                'success': False,
                'error': f'任务 ID {task_id} 不存在'
            })
            return

        deleted_task = tasks.pop(task_id)

        self._send_json_response(200, {
            'success': True,
            'message': '任务删除成功',
            'task': deleted_task
        })

    def log_message(self, format, *args):
        """自定义日志格式"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        print(f"[{timestamp}] {args[0]}")


def run_server(port=8000):
    """启动HTTP服务器"""
    server = HTTPServer(('localhost', port), TaskHandler)
    print(f"=" * 60)
    print(f"轻量级任务管理HTTP服务器")
    print(f"=" * 60)
    print(f"服务器已启动: http://localhost:{port}")
    print(f"API端点: http://localhost:{port}/api/tasks")
    print(f"\n支持的HTTP方法:")
    print(f"  GET    /api/tasks       - 获取所有任务")
    print(f"  GET    /api/tasks/{'{id}'} - 获取单个任务")
    print(f"  POST   /api/tasks       - 创建新任务")
    print(f"  PUT    /api/tasks/{'{id}'} - 更新任务")
    print(f"  DELETE /api/tasks/{'{id}'} - 删除任务")
    print(f"\n按 Ctrl+C 停止服务器")
    print(f"=" * 60)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止")
        server.shutdown()


if __name__ == '__main__':
    run_server()
