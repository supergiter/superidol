# 测试 DeepSeek API 连通性
import os
from dotenv import load_dotenv
from openai import OpenAI

# 加载环境变量
load_dotenv()

api_key = os.getenv("DEEPSEEK_API_KEY")
base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

print(f"API Key 是否存在: {'是' if api_key else '否'}")
print(f"使用端点: {base_url}")

# 初始化客户端
client = OpenAI(api_key=api_key, base_url=base_url)

# 发起请求
response = client.chat.completions.create(
    model="deepseek-chat",
    messages=[
        {"role": "user", "content": '请回复一句话: "Hello Radar"'}
    ],
    max_tokens=50
)

print(f"\nAPI 返回内容: {response.choices[0].message.content}")
print(f"使用 token: {response.usage.total_tokens if response.usage else 'N/A'}")
