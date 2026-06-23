"""
File: player_interact.py
Description: 玩家与NPC交互模块。支持玩家在模拟过程中与NPC进行对话，
对话内容会存入NPC的Memory Stream，实现NPC对玩家的持久记忆。
"""
import sys
import datetime
import re
import json
sys.path.append('../../')

from global_methods import *
from persona.memory_structures.associative_memory import *
from persona.memory_structures.scratch import *
from persona.cognitive_modules.retrieve import *
from persona.prompt_template.run_gpt_zh_prompt import *


def generate_player_chat_utterance(persona, player_name, retrieved,
                                    curr_chat, player_input):
  """
  生成NPC对玩家输入的回复。

  INPUT:
    persona: NPC的Persona实例
    player_name: 玩家的名字
    retrieved: 检索到的相关记忆
    curr_chat: 当前对话列表 [["speaker", "utterance"], ...]
    player_input: 玩家的最新输入
  OUTPUT:
    (utterance, end): NPC的回复字符串和是否结束对话的布尔值
  """
  # 构建检索到的记忆字符串
  retrieved_str = ""
  for key, vals in retrieved.items():
    for v in vals:
      retrieved_str += f"- {v.description}\n"
  if not retrieved_str:
    retrieved_str = "- (没有关于该玩家的记忆)\n"

  # 构建当前情境
  curr_context = f"{persona.scratch.name}正在{persona.scratch.act_description}" if persona.scratch.act_description else f"{persona.scratch.name}正在休息"

  # 构建当前位置
  curr_location = "小镇中"
  if persona.scratch.act_address and ":" in persona.scratch.act_address:
    parts = persona.scratch.act_address.split(":")
    if len(parts) >= 3:
      curr_location = parts[-2]

  # 构建对话历史字符串
  convo_str = ""
  for i in curr_chat:
    convo_str += f"{i[0]}: {i[1]}\n"
  if not convo_str:
    convo_str = "[对话还没有开始]\n"

  try:
    utterance, end = run_gpt_prompt_player_chat(
      persona, player_name, retrieved_str, curr_context,
      curr_location, convo_str, player_input)
  except Exception as e:
    print(f"生成回复时出错: {e}")
    utterance = "..."
    end = False

  return utterance, end


def save_player_chat_to_memory(persona, player_name, curr_chat, curr_time):
  """
  将玩家与NPC的对话存入NPC的Memory Stream。

  INPUT:
    persona: NPC的Persona实例
    player_name: 玩家的名字
    curr_chat: 对话列表 [["speaker", "utterance"], ...]
    curr_time: 当前时间 datetime实例
  OUTPUT:
    None (直接修改persona的associative memory)
  """
  if not curr_chat:
    return

  # 1. 生成对话摘要
  convo_str = ""
  for row in curr_chat:
    convo_str += f'{row[0]}: "{row[1]}"\n'

  try:
    summary = run_gpt_prompt_summarize_player_convo(
      persona, player_name, convo_str)[0]
  except:
    summary = f"与玩家{player_name}的对话"

  # 2. 生成事件三元组 (SPO)
  try:
    s, p, o = run_gpt_prompt_event_triple(
      f"与{player_name}交谈关于{summary}", persona)[0]
  except:
    s, p, o = persona.scratch.name, "与交谈", player_name

  # 3. 计算重要性分数（与玩家对话的重要性较高）
  try:
    poignancy = run_gpt_prompt_chat_poignancy(
      persona, f"与玩家{player_name}交谈")[0]
    # 玩家交互额外加权
    poignancy = min(poignancy + 2, 10)
  except:
    poignancy = 7

  # 4. 提取关键词
  try:
    keywords = run_gpt_prompt_extract_keywords(
      persona, f"{persona.scratch.name}与{player_name}交谈关于{summary}")[0]
  except:
    keywords = set([player_name, "对话"])

  # 5. 生成对话描述
  description = f"与玩家{player_name}交谈关于{summary}"

  # 6. 生成嵌入向量
  embedding_pair = (description, get_embedding(description))

  # 7. 创建Chat节点存入关联记忆
  created = curr_time
  expiration = curr_time + datetime.timedelta(days=30)

  persona.a_mem.add_chat(
    created, expiration, s, p, o,
    description, keywords, poignancy,
    embedding_pair, curr_chat)

  # 8. 生成对话后的思考（planning thought）
  all_utt = ""
  for row in curr_chat:
    all_utt += f"{row[0]}: {row[1]}\n"

  try:
    planning_thought = run_gpt_prompt_planning_thought_on_convo(
      persona, all_utt)[0]
    if planning_thought and planning_thought != "...":
      thought_s, thought_p, thought_o = run_gpt_prompt_event_triple(
        planning_thought, persona)[0]
      thought_keywords = set([thought_s, thought_p, thought_o])
      thought_poignancy = run_gpt_prompt_event_poignancy(
        persona, planning_thought)[0]
      thought_embedding = (planning_thought, get_embedding(planning_thought))
      persona.a_mem.add_thought(
        created, expiration, thought_s, thought_p, thought_o,
        planning_thought, thought_keywords, thought_poignancy,
        thought_embedding, None)
  except:
    pass

  # 9. 生成备忘录
  try:
    memo = run_gpt_prompt_memo_on_convo(persona, all_utt)[0]
    if memo and memo != "...":
      memo_desc = f"与{player_name}交谈后的备忘: {memo}"
      memo_s, memo_p, memo_o = run_gpt_prompt_event_triple(
        memo_desc, persona)[0]
      memo_keywords = set([memo_s, memo_p, memo_o, player_name])
      memo_poignancy = run_gpt_prompt_event_poignancy(
        persona, memo_desc)[0]
      memo_embedding = (memo_desc, get_embedding(memo_desc))
      persona.a_mem.add_thought(
        created, expiration, memo_s, memo_p, memo_o,
        memo_desc, memo_keywords, memo_poignancy,
        memo_embedding, None)
  except:
    pass

  print(f"[记忆已存储] {persona.scratch.name}记住了与{player_name}的对话")


def player_chat_session(persona, player_name, curr_time):
  """
  玩家与NPC的交互式对话会话。对话内容存入NPC的Memory Stream。

  INPUT:
    persona: NPC的Persona实例
    player_name: 玩家的名字
    curr_time: 当前时间 datetime实例
  OUTPUT:
    curr_chat: 对话列表
  """
  # 确保NPC有当前时间
  if not persona.scratch.curr_time:
    persona.scratch.curr_time = curr_time

  curr_chat = []
  print(f"\n{'='*50}")
  print(f"  与 {persona.scratch.name} 的对话")
  print(f"  NPC当前状态: {persona.scratch.act_description or '休息中'}")
  print(f"  输入 'end_convo' 结束对话")
  print(f"{'='*50}\n")

  # 先检索NPC关于玩家的记忆，展示NPC是否认识玩家
  focal_points = [player_name]
  retrieved = new_retrieve(persona, focal_points, 10)
  memory_hints = []
  for key, vals in retrieved.items():
    for v in vals[:3]:
      memory_hints.append(v.description)

  if memory_hints:
    print(f"  [{persona.scratch.name}想起了关于{player_name}的事...]")
    for hint in memory_hints[:2]:
      print(f"  - {hint}")
    print()

  while True:
    try:
      player_input = input(f"[{player_name}]: ").strip()
    except EOFError:
      break

    if not player_input:
      continue
    if player_input.lower() == "end_convo":
      print(f"\n  [{persona.scratch.name}: 再见！]")
      break

    # 检索相关记忆
    focal_points = [player_name, player_input]
    retrieved = new_retrieve(persona, focal_points, 50)

    # 生成NPC回复
    npc_response, end = generate_player_chat_utterance(
      persona, player_name, retrieved, curr_chat, player_input)

    # 记录对话
    curr_chat += [[player_name, player_input]]
    curr_chat += [[persona.scratch.name, npc_response]]

    print(f"[{persona.scratch.name}]: {npc_response}")

    if end:
      print(f"\n  [{persona.scratch.name}结束了对话]")
      break

  # 将对话存入NPC的Memory Stream
  if curr_chat:
    save_player_chat_to_memory(persona, player_name, curr_chat,
                               persona.scratch.curr_time)

  print(f"\n{'='*50}")
  print(f"  对话结束 - {len(curr_chat)}条消息")
  print(f"  {persona.scratch.name}已记住这次对话")
  print(f"{'='*50}\n")

  return curr_chat
