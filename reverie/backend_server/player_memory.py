"""
File: player_memory.py
Description: 玩家记忆持久化模块。支持将NPC关于玩家的记忆导出/导入，
实现跨模拟会话的记忆持久化。
"""
import json
import datetime
import os
import sys
sys.path.append('../')

from global_methods import *
from persona.memory_structures.associative_memory import *
from persona.prompt_template.gpt_structure import *


# 玩家记忆存储目录
PLAYER_MEMORY_DIR = "player_memories"


def _ensure_dir(path):
  if not os.path.exists(path):
    os.makedirs(path)


def _get_player_memory_path(player_name, persona_name):
  """
  获取玩家记忆文件的路径。

  INPUT:
    player_name: 玩家名字
    persona_name: NPC名字
  OUTPUT:
    记忆文件的路径字符串
  """
  safe_player = player_name.replace(" ", "_")
  safe_persona = persona_name.replace(" ", "_")
  return os.path.join(PLAYER_MEMORY_DIR,
                      f"{safe_player}__{safe_persona}.json")


def export_player_memories(persona, player_name, sim_code=None):
  """
  将NPC关于玩家的记忆导出到JSON文件。

  INPUT:
    persona: NPC的Persona实例
    player_name: 玩家名字
    sim_code: 当前模拟代码（可选，用于日志）
  OUTPUT:
    导出的记忆数量
  """
  _ensure_dir(PLAYER_MEMORY_DIR)

  # 收集与玩家相关的记忆节点
  player_memories = []

  # 从事件记忆中搜索
  for node in persona.a_mem.seq_event:
    if _is_player_related(node, player_name):
      player_memories.append(_node_to_dict(node))

  # 从对话记忆中搜索
  for node in persona.a_mem.seq_chat:
    if _is_player_related(node, player_name):
      player_memories.append(_node_to_dict(node))

  # 从思考记忆中搜索
  for node in persona.a_mem.seq_thought:
    if _is_player_related(node, player_name):
      player_memories.append(_node_to_dict(node))

  # 读取已有记忆文件并合并
  memory_path = _get_player_memory_path(player_name, persona.scratch.name)
  existing_memories = []
  if os.path.exists(memory_path):
    with open(memory_path, 'r', encoding='utf-8') as f:
      existing_memories = json.load(f)

  # 合并：基于description去重
  existing_descs = set()
  for m in existing_memories:
    existing_descs.add(m.get("description", ""))

  new_count = 0
  for m in player_memories:
    if m.get("description", "") not in existing_descs:
      existing_memories.append(m)
      existing_descs.add(m.get("description", ""))
      new_count += 1

  # 保存
  with open(memory_path, 'w', encoding='utf-8') as f:
    json.dump(existing_memories, f, ensure_ascii=False, indent=2)

  print(f"[记忆导出] {persona.scratch.name}关于{player_name}的记忆: "
        f"共{len(existing_memories)}条, 新增{new_count}条")
  print(f"  保存路径: {memory_path}")
  return new_count


def import_player_memories(persona, player_name, curr_time=None):
  """
  从JSON文件导入玩家相关记忆到NPC的Memory Stream。

  INPUT:
    persona: NPC的Persona实例
    player_name: 玩家名字
    curr_time: 当前时间（用于设置记忆时间戳）
  OUTPUT:
    导入的记忆数量
  """
  memory_path = _get_player_memory_path(player_name, persona.scratch.name)

  if not os.path.exists(memory_path):
    print(f"[记忆导入] 未找到{persona.scratch.name}关于{player_name}的记忆文件")
    print(f"  期望路径: {memory_path}")
    return 0

  with open(memory_path, 'r', encoding='utf-8') as f:
    memories = json.load(f)

  if not memories:
    print(f"[记忆导入] 记忆文件为空")
    return 0

  # 获取NPC已有记忆的描述集合，避免重复导入
  existing_descs = set()
  for node in persona.a_mem.seq_event:
    existing_descs.add(node.description)
  for node in persona.a_mem.seq_chat:
    existing_descs.add(node.description)
  for node in persona.a_mem.seq_thought:
    existing_descs.add(node.description)

  import_count = 0
  for m in memories:
    desc = m.get("description", "")
    if desc in existing_descs:
      continue

    # 解析时间
    try:
      created = datetime.datetime.strptime(
        m["created"], '%Y-%m-%d %H:%M:%S')
    except:
      created = curr_time or datetime.datetime.now()

    expiration = created + datetime.timedelta(days=30)

    node_type = m.get("type", "event")
    s = m.get("subject", persona.scratch.name)
    p = m.get("predicate", "回忆")
    o = m.get("object", player_name)
    keywords = set(m.get("keywords", [player_name]))
    poignancy = m.get("poignancy", 5)
    filling = m.get("filling", None)

    # 生成嵌入向量
    embedding_pair = (desc, get_embedding(desc))

    if node_type == "chat":
      persona.a_mem.add_chat(
        created, expiration, s, p, o,
        desc, keywords, poignancy,
        embedding_pair, filling)
    elif node_type == "thought":
      persona.a_mem.add_thought(
        created, expiration, s, p, o,
        desc, keywords, poignancy,
        embedding_pair, filling)
    else:
      persona.a_mem.add_event(
        created, expiration, s, p, o,
        desc, keywords, poignancy,
        embedding_pair, filling)

    existing_descs.add(desc)
    import_count += 1

  print(f"[记忆导入] {persona.scratch.name}加载了关于{player_name}的"
        f"{import_count}条记忆 (共{len(memories)}条)")
  return import_count


def compress_player_memories(persona, player_name):
  """
  压缩NPC关于玩家的记忆。当记忆过多时，将琐碎的日常对话压缩为高层摘要。

  INPUT:
    persona: NPC的Persona实例
    player_name: 玩家名字
  OUTPUT:
    压缩后的记忆数量
  """
  # 收集与玩家相关的Chat节点
  player_chats = []
  for node in persona.a_mem.seq_chat:
    if _is_player_related(node, player_name):
      player_chats.append(node)

  # 如果记忆不多，不需要压缩
  if len(player_chats) <= 5:
    print(f"[记忆压缩] {persona.scratch.name}关于{player_name}的记忆仅"
          f"{len(player_chats)}条，无需压缩")
    return 0

  # 将较早的对话压缩为摘要
  # 保留最近的5条对话，压缩其余的
  chats_to_compress = player_chats[5:]
  chats_to_keep = player_chats[:5]

  if not chats_to_compress:
    return 0

  # 构建待压缩的对话内容
  all_convo = ""
  for node in chats_to_compress:
    all_convo += f"- {node.description}\n"

  # 使用LLM生成压缩摘要
  try:
    summary = _generate_memory_summary(persona, player_name, all_convo)
  except:
    summary = f"与{player_name}有过多次交谈"

  # 创建压缩后的Thought节点
  created = persona.scratch.curr_time or datetime.datetime.now()
  expiration = created + datetime.timedelta(days=60)

  s = persona.scratch.name
  p = "回忆"
  o = f"与{player_name}的过往"

  description = f"关于{player_name}的回忆摘要: {summary}"
  keywords = set([player_name, "回忆", "过往"])
  poignancy = 8  # 压缩后的摘要重要性较高
  embedding_pair = (description, get_embedding(description))

  persona.a_mem.add_thought(
    created, expiration, s, p, o,
    description, keywords, poignancy,
    embedding_pair, None)

  # 注意：我们不删除原始节点，因为Memory Stream的设计不支持删除
  # 压缩后的Thought节点会因为更高的poignancy分数在检索时优先被召回

  compressed_count = len(chats_to_compress)
  print(f"[记忆压缩] {persona.scratch.name}关于{player_name}的"
        f"{compressed_count}条旧对话已压缩为摘要")
  print(f"  摘要: {summary[:100]}...")
  return compressed_count


def list_player_memories(player_name=None):
  """
  列出所有已保存的玩家记忆文件。

  INPUT:
    player_name: 可选，指定玩家名字进行过滤
  OUTPUT:
    记忆文件列表
  """
  if not os.path.exists(PLAYER_MEMORY_DIR):
    print("[记忆列表] 没有找到任何玩家记忆文件")
    return []

  files = os.listdir(PLAYER_MEMORY_DIR)
  json_files = [f for f in files if f.endswith('.json')]

  if player_name:
    safe_player = player_name.replace(" ", "_")
    json_files = [f for f in json_files if f.startswith(safe_player)]

  if not json_files:
    print(f"[记忆列表] 没有找到相关记忆文件")
    return []

  print(f"[记忆列表] 共{len(json_files)}个记忆文件:")
  for f in json_files:
    # 解析文件名: player__persona.json
    parts = f.replace('.json', '').split('__')
    if len(parts) == 2:
      p_name = parts[0].replace('_', ' ')
      npc_name = parts[1].replace('_', ' ')
      filepath = os.path.join(PLAYER_MEMORY_DIR, f)
      with open(filepath, 'r', encoding='utf-8') as fh:
        memories = json.load(fh)
      print(f"  玩家: {p_name} | NPC: {npc_name} | 记忆数: {len(memories)}")
    else:
      print(f"  {f}")

  return json_files


# ==================== 内部辅助函数 ====================

def _is_player_related(node, player_name):
  """判断记忆节点是否与玩家相关"""
  # 检查object字段
  if node.object and player_name.lower() in str(node.object).lower():
    return True
  # 检查描述
  if player_name.lower() in node.description.lower():
    return True
  # 检查关键词
  for kw in node.keywords:
    if player_name.lower() in kw.lower():
      return True
  # 检查SPO三元组
  if (node.subject and player_name.lower() in str(node.subject).lower()):
    return True
  if (node.predicate and player_name.lower() in str(node.predicate).lower()):
    return True
  return False


def _node_to_dict(node):
  """将ConceptNode转换为可序列化的字典"""
  d = dict()
  d["type"] = node.type
  d["depth"] = node.depth
  d["created"] = node.created.strftime('%Y-%m-%d %H:%M:%S')
  d["expiration"] = None
  if node.expiration:
    d["expiration"] = node.expiration.strftime('%Y-%m-%d %H:%M:%S')
  d["subject"] = node.subject
  d["predicate"] = node.predicate
  d["object"] = node.object
  d["description"] = node.description
  d["poignancy"] = node.poignancy
  d["keywords"] = list(node.keywords)
  d["filling"] = node.filling
  return d


def _generate_memory_summary(persona, player_name, memory_content):
  """使用LLM生成记忆压缩摘要"""
  prompt = f"""以下是{persona.scratch.name}关于玩家{player_name}的多段记忆:

{memory_content}

请用2-3句话总结{persona.scratch.name}与{player_name}之间的主要互动和关系。只输出总结内容，不要解释。"""

  try:
    from persona.prompt_template.gpt_structure import ChatGPT_request
    summary = ChatGPT_request(prompt, max_tokens=200)
    return summary.strip()
  except:
    return f"与{player_name}有过多次交谈"
