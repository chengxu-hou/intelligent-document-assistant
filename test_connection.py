import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

# 1. 加载环境变量
load_dotenv()

# 2. 用标准的 LangChain 架构包装你的 gpt-4o 核心
# 这样后面你的项目才能无缝接入知识库
llm = ChatOpenAI(
    model="openai/gpt-4o",  # 👈 既然官方原生支持这个名字，LangChain 也会完美透传
    openai_api_key=os.getenv("OPENAI_API_KEY"),
    openai_api_base=os.getenv("OPENAI_API_BASE"), # 确保是 https://models.github.ai/inference
    temperature=0.7
)

try:
    print("正在切换至 LangChain 骨架连接 GitHub Models... 🚀")
    # LangChain 的标准调用方法是 invoke
    response = llm.invoke("你好！请用一句话证明你已经准备好协助我开发 RAG 系统了。")
    print("\n--- LangChain 节点响应成功！🎉 ---")
    print(response.content)
    print("---------------------------------")
except Exception as e:
    print(f"\n❌ LangChain 适配失败，错误原因:\n{e}")



