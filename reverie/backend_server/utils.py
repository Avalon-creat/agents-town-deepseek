import os
import openai

# ==========================================
# 1. 大模型 API 配置区域 (针对 DeepSeek 修改)
# ==========================================
# 全局劫持基础请求地址到 DeepSeek
openai.api_base = "https://api.deepseek.com/v1"

# 从环境变量读取；gpt_structure.py 依赖变量名 openai_api_key
openai_api_key = os.getenv("DEEPSEEK_API_KEY", os.getenv("OPENAI_API_KEY", ""))
if not openai_api_key:
  raise ValueError("请设置环境变量 DEEPSEEK_API_KEY 或 OPENAI_API_KEY")

# 填写你的名字 (用于本地日志记录)
key_owner = "Avalon"

# ==========================================
# 2. 小镇核心路径与环境配置 (绝不能删除！)
# ==========================================
# 前端静态资源与地图矩阵路径
maze_assets_loc = "../../environment/frontend_server/static_dirs/assets"
env_matrix = f"{maze_assets_loc}/the_ville/matrix"
env_visuals = f"{maze_assets_loc}/the_ville/visuals"

# 游戏存档与临时文件路径
fs_storage = "../../environment/frontend_server/storage"
fs_temp_storage = "../../environment/frontend_server/temp_storage"

# 碰撞体积块 ID (决定 NPC 哪里不能走)
collision_block_id = "32125"

# 开启控制台调试输出
debug = True