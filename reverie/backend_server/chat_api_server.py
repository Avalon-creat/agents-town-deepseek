"""
File: chat_api_server.py
Description: 线程化HTTP API服务器，提供玩家与NPC交互的REST接口。
在reverie.py的主进程中以守护线程运行，直接访问内存中的persona对象。
"""
import json
import datetime
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

# 全局引用，由reverie.py设置
_personas = {}
_curr_time = None


def set_personas(personas, curr_time):
  global _personas, _curr_time
  _personas = personas
  _curr_time = curr_time


def update_curr_time(curr_time):
  global _curr_time
  _curr_time = curr_time


class ChatAPIHandler(BaseHTTPRequestHandler):
  """处理玩家交互API请求"""

  def _set_headers(self, status=200):
    self.send_response(status)
    self.send_header('Content-Type', 'application/json; charset=utf-8')
    self.send_header('Access-Control-Allow-Origin', '*')
    self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
    self.send_header('Access-Control-Allow-Headers', 'Content-Type')
    self.end_headers()

  def _send_json(self, data, status=200):
    self._set_headers(status)
    self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

  def _read_body(self):
    content_length = int(self.headers.get('Content-Length', 0))
    if content_length:
      return json.loads(self.rfile.read(content_length).decode('utf-8'))
    return {}

  def do_OPTIONS(self):
    self._set_headers()

  def do_GET(self):
    if self.path == '/api/npcs':
      self._handle_list_npcs()
    elif self.path.startswith('/api/memory/list'):
      self._handle_list_memories()
    else:
      self._send_json({"error": "Not found"}, 404)

  def do_POST(self):
    if self.path == '/api/chat/start':
      self._handle_chat_start()
    elif self.path == '/api/chat/message':
      self._handle_chat_message()
    elif self.path == '/api/chat/end':
      self._handle_chat_end()
    elif self.path == '/api/memory/save':
      self._handle_memory_save()
    elif self.path == '/api/memory/load':
      self._handle_memory_load()
    elif self.path == '/api/memory/compress':
      self._handle_memory_compress()
    else:
      self._send_json({"error": "Not found"}, 404)

  def _handle_list_npcs(self):
    """列出所有可交互的NPC"""
    npc_list = []
    for name, persona in _personas.items():
      npc_list.append({
        "name": name,
        "name_underscore": name.replace(" ", "_"),
        "current_action": persona.scratch.act_description or "休息中",
        "current_location": persona.scratch.act_address or "小镇中"
      })
    self._send_json({"npcs": npc_list})

  def _handle_chat_start(self):
    """开始与NPC的对话会话"""
    data = self._read_body()
    persona_name = data.get("persona_name", "")
    player_name = data.get("player_name", "旅行者")

    if persona_name not in _personas:
      self._send_json({"error": f"未找到NPC: {persona_name}"}, 400)
      return

    persona = _personas[persona_name]

    # 检索NPC关于玩家的记忆
    from persona.cognitive_modules.retrieve import new_retrieve
    focal_points = [player_name]
    retrieved = new_retrieve(persona, focal_points, 10)
    memory_hints = []
    for key, vals in retrieved.items():
      for v in vals[:3]:
        memory_hints.append(v.description)

    # 构建NPC状态信息
    npc_status = {
      "name": persona.scratch.name,
      "current_action": persona.scratch.act_description or "休息中",
      "current_location": persona.scratch.act_address or "小镇中",
      "memory_hints": memory_hints[:3],
      "knows_player": len(memory_hints) > 0
    }

    self._send_json({
      "status": "ok",
      "npc": npc_status,
      "player_name": player_name
    })

  def _handle_chat_message(self):
    """发送消息给NPC并获取回复"""
    data = self._read_body()
    persona_name = data.get("persona_name", "")
    player_name = data.get("player_name", "旅行者")
    message = data.get("message", "")
    chat_history = data.get("chat_history", [])

    if not message:
      self._send_json({"error": "消息不能为空"}, 400)
      return

    if persona_name not in _personas:
      self._send_json({"error": f"未找到NPC: {persona_name}"}, 400)
      return

    persona = _personas[persona_name]

    # 确保NPC有当前时间
    if not persona.scratch.curr_time and _curr_time:
      persona.scratch.curr_time = _curr_time

    # 检索相关记忆
    from persona.cognitive_modules.retrieve import new_retrieve
    focal_points = [player_name, message]
    retrieved = new_retrieve(persona, focal_points, 50)

    # 生成NPC回复
    from persona.cognitive_modules.player_interact import (
      generate_player_chat_utterance)
    npc_response, end = generate_player_chat_utterance(
      persona, player_name, retrieved, chat_history, message)

    # 更新对话历史
    updated_history = chat_history + [
      [player_name, message],
      [persona.scratch.name, npc_response]
    ]

    self._send_json({
      "status": "ok",
      "npc_response": npc_response,
      "chat_history": updated_history,
      "conversation_ended": end
    })

  def _handle_chat_end(self):
    """结束对话并将对话存入NPC的Memory Stream"""
    data = self._read_body()
    persona_name = data.get("persona_name", "")
    player_name = data.get("player_name", "旅行者")
    chat_history = data.get("chat_history", [])

    if persona_name not in _personas:
      self._send_json({"error": f"未找到NPC: {persona_name}"}, 400)
      return

    if not chat_history:
      self._send_json({"status": "ok", "message": "无对话内容"})
      return

    persona = _personas[persona_name]
    curr_time = persona.scratch.curr_time or _curr_time or datetime.datetime.now()

    # 将对话存入NPC的Memory Stream
    from persona.cognitive_modules.player_interact import (
      save_player_chat_to_memory)
    save_player_chat_to_memory(persona, player_name, chat_history, curr_time)

    self._send_json({
      "status": "ok",
      "message": f"{persona.scratch.name}已记住与{player_name}的对话"
    })

  def _handle_memory_save(self):
    """导出NPC关于玩家的记忆"""
    data = self._read_body()
    player_name = data.get("player_name", "旅行者")
    persona_name = data.get("persona_name", None)

    from player_memory import export_player_memories

    if persona_name and persona_name in _personas:
      count = export_player_memories(_personas[persona_name], player_name)
    else:
      count = 0
      for p_name, persona in _personas.items():
        count += export_player_memories(persona, player_name)

    self._send_json({"status": "ok", "exported_count": count})

  def _handle_memory_load(self):
    """导入玩家记忆到NPC"""
    data = self._read_body()
    player_name = data.get("player_name", "旅行者")
    persona_name = data.get("persona_name", None)

    from player_memory import import_player_memories

    curr_time = _curr_time or datetime.datetime.now()

    if persona_name and persona_name in _personas:
      count = import_player_memories(
        _personas[persona_name], player_name, curr_time)
    else:
      count = 0
      for p_name, persona in _personas.items():
        count += import_player_memories(persona, player_name, curr_time)

    self._send_json({"status": "ok", "imported_count": count})

  def _handle_memory_compress(self):
    """压缩NPC关于玩家的记忆"""
    data = self._read_body()
    player_name = data.get("player_name", "旅行者")
    persona_name = data.get("persona_name", None)

    from player_memory import compress_player_memories

    if persona_name and persona_name in _personas:
      count = compress_player_memories(_personas[persona_name], player_name)
    else:
      count = 0
      for p_name, persona in _personas.items():
        count += compress_player_memories(persona, player_name)

    self._send_json({"status": "ok", "compressed_count": count})

  def _handle_list_memories(self):
    """列出已保存的记忆文件"""
    from player_memory import list_player_memories
    list_player_memories()
    self._send_json({"status": "ok"})

  def log_message(self, format, *args):
    """静默日志，避免干扰主进程输出"""
    pass


def start_chat_api_server(personas, port=8001):
  """在守护线程中启动聊天API服务器"""
  set_personas(personas, None)
  server = HTTPServer(('127.0.0.1', port), ChatAPIHandler)
  thread = threading.Thread(target=server.serve_forever, daemon=True)
  thread.start()
  print(f"[聊天API] 服务器已启动: http://127.0.0.1:{port}")
  return server
