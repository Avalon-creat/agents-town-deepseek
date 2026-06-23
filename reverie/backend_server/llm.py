import os
import re
import json
import asyncio
import logging
from openai import AsyncOpenAI

# 配置日志，方便调试高并发请求
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class DeepSeekGateway:
    def __init__(self, api_key: str = None, base_url: str = "https://api.deepseek.com/v1"):
        """
        初始化大模型异步网关
        """
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY")
        if not self.api_key:
            raise ValueError("未找到 API Key！请传入 api_key 或设置环境变量 DEEPSEEK_API_KEY。")
        
        # 劫持 OpenAI 的异步客户端，指向 DeepSeek 接口
        self.client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=base_url
        )
        self.model = "deepseek-chat"

    @staticmethod
    def _clean_json_response(raw_text: str) -> dict:
        """
        核心中间件：剥离 Markdown 标记并提取纯净的 JSON 字典
        """
        # 1. 尝试直接解析（应对模型表现完美的情况）
        try:
            return json.loads(raw_text)
        except json.JSONDecodeError:
            pass

        # 2. 使用正则表达式剥离 Markdown (如 ```json ... ```)
        pattern = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)
        match = pattern.search(raw_text)
        
        if match:
            json_str = match.group(1)
            try:
                return json.loads(json_str)
            except json.JSONDecodeError as e:
                logger.error(f"正则清洗后仍无法解析 JSON。错误: {e}\n清洗后文本: {json_str}")
                raise
        
        # 3. 兜底方案：强行寻找文本中的大括号 {}，截取并解析
        start_idx = raw_text.find('{')
        end_idx = raw_text.rfind('}')
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            json_str = raw_text[start_idx:end_idx+1]
            try:
                return json.loads(json_str)
            except json.JSONDecodeError as e:
                logger.error(f"大括号截取后仍无法解析 JSON。错误: {e}")
                raise

        # 4. 彻底失败
        logger.error(f"大模型返回的格式完全不符合 JSON 标准。\n原始返回: {raw_text}")
        raise ValueError("无法从大模型响应中提取有效的 JSON 字典。")

    async def generate_structured_action(self, system_prompt: str, user_prompt: str, temperature: float = 0.7, max_retries: int = 3) -> dict:
        """
        发送异步请求并返回字典化的结果
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        for attempt in range(max_retries):
            try:
                # 发起异步请求
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    # 如果 DeepSeek 支持强制 JSON，可取消下方注释；若不支持则依赖上面的中间件清洗
                    # response_format={"type": "json_object"} 
                )
                
                raw_content = response.choices[0].message.content
                
                # 经过中间件清洗并返回纯净字典
                return self._clean_json_response(raw_content)

            except Exception as e:
                logger.warning(f"请求失败 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt == max_retries - 1:
                    logger.error("已达到最大重试次数，放弃当前请求。")
                    raise
                # 指数退避，防止频繁请求被封禁：1s, 2s, 4s...
                await asyncio.sleep(2 ** attempt)


# ==========================================
# 本地联通性测试脚本 (仅在直接运行此文件时执行)
# ==========================================
if __name__ == "__main__":
    # 填入你的真实 API KEY 进行测试
    # os.environ["DEEPSEEK_API_KEY"] = "your-deepseek-api-key-here"
    
    async def run_test():
        try:
            gateway = DeepSeekGateway()
            
            system_prompt = "你是一个斯坦福小镇的NPC。请必须以纯JSON格式返回你的动作，包含字段：'action'和'target'。"
            user_prompt = "你现在感到很饿，并且看到了一个苹果。"
            
            print("正在向 DeepSeek 发送测试请求...")
            result = await gateway.generate_structured_action(
                system_prompt=system_prompt,
                user_prompt=user_prompt
            )
            
            print("\n🎉 测试成功！提取到的纯净字典如下：")
            print(result)
            print(f"数据类型: {type(result)}")
            
        except Exception as e:
            print(f"\n❌ 测试失败，请检查 API Key 或网络: {e}")

    # 运行异步测试
    asyncio.run(run_test())