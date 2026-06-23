import os
import uuid
from datetime import datetime
import chromadb
from sentence_transformers import SentenceTransformer

class MemoryBank:
    """
    智能体记忆中心 (取代原版的 associative_memory.py)
    使用 ChromaDB 进行本地向量持久化，使用本地模型计算余弦相似度。
    """
    def __init__(self, storage_path="../../storage/vector_db"):
        # 1. 初始化 ChromaDB 本地持久化客户端
        # 如果目录不存在会自动创建
        os.makedirs(storage_path, exist_ok=True)
        self.client = chromadb.PersistentClient(path=storage_path)
        
        # 2. 加载本地 Embedding 模型 (无需联网，无需 API Key)
        # 注意：因为汉化版的提示词和记忆是中文的，这里必须使用支持中文的向量模型
        # 'shibing624/text2vec-base-chinese' 只有 100MB 左右，MacBook 运行极快
        print("正在加载本地向量模型 (首次运行会自动下载权重)...")
        self.embedder = SentenceTransformer('shibing624/text2vec-base-chinese')
        print("向量模型加载完毕。")

        # 3. 获取或创建名为 "agent_memories" 的集合 (Collection)
        # 我们把所有 NPC 的记忆放在一个表里，通过 metadata 中的 agent_id 进行隔离查询
        self.collection = self.client.get_or_create_collection(
            name="agent_memories",
            metadata={"hnsw:space": "cosine"} # 使用余弦相似度计算距离
        )

    def add_memory(self, agent_id: str, text: str, importance: int = 5, mem_type: str = "observation"):
        """
        向记忆流中添加一条新记忆
        
        :param agent_id: 角色名称 (如 "Isabella")
        :param text: 记忆的具体文本描述 (如 "Isabella在咖啡馆看到Klaus")
        :param importance: 记忆重要性评分 (1-10，原版由大模型打分，此处可传参)
        :param mem_type: 记忆类型 (观察 observation / 对话 chat / 反思 reflection)
        """
        mem_id = str(uuid.uuid4()) # 生成唯一记忆 ID
        timestamp = datetime.now().isoformat()
        
        # 将自然语言转化为高维向量
        embedding = self.embedder.encode(text).tolist()

        # 存入 ChromaDB
        self.collection.add(
            ids=[mem_id],
            embeddings=[embedding],
            documents=[text],
            metadatas=[{
                "agent_id": agent_id,
                "importance": importance,
                "created_at": timestamp,
                "last_accessed": timestamp,
                "type": mem_type
            }]
        )
        return mem_id

    def query_memory(self, agent_id: str, query_text: str, n_results: int = 5):
        """
        根据当前情境检索最相关的记忆 (取代 retrieve.py)
        
        :param agent_id: 正在进行回忆的角色名称
        :param query_text: 触发回忆的文本 (如 "关于Klaus的情报")
        :param n_results: 需要召回的相关记忆条数
        :return: (文档列表, 元数据列表)
        """
        query_embedding = self.embedder.encode(query_text).tolist()

        # 在 ChromaDB 中进行向量空间检索
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where={"agent_id": agent_id} # 极其关键：只检索该角色的记忆，不偷看别人的
        )
        
        # 提取并返回结果
        if results['documents'] and len(results['documents']) > 0:
            return results['documents'][0], results['metadatas'][0]
        return [], []

# ==========================================
# 独立测试模块 (可以直接运行此文件测试数据库)
# ==========================================
if __name__ == "__main__":
    # 实例化数据库
    db = MemoryBank(storage_path="./test_vector_db")
    
    agent_name = "Isabella"
    
    print(f"\n[测试] 正在为 {agent_name} 写入记忆...")
    db.add_memory(agent_name, "我今天早上在公园散步，看到了一只可爱的小狗。", importance=3)
    db.add_memory(agent_name, "Klaus 告诉我他最近在研究一种新的炼金术。", importance=8, mem_type="chat")
    db.add_memory(agent_name, "我的钥匙丢在了酒馆的吧台上。", importance=6)
    db.add_memory("Bob", "我讨厌 Isabella。", importance=7) # 另一个 NPC 的记忆
    
    test_query = "Klaus最近在干嘛？"
    print(f"\n[测试] {agent_name} 正在思考：'{test_query}'")
    
    docs, metas = db.query_memory(agent_name, test_query, n_results=2)
    
    print("\n[检索结果]")
    for i in range(len(docs)):
        print(f"记忆内容: {docs[i]}")
        print(f"记忆属性: {metas[i]}")
        print("-" * 20)