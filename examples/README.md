# Python 实验源码

直接在[课程首页](../README.md)选一章，正文里有讲解和已运行的结果。想改代码，可以从文章开头进入对应的 Google Colab 笔记本。

此目录供维护者核对源码与输出。每个 ch 文件对应一个 out 文件。每个 ch 文件使用合成数据或临时数据库，无需 API 密钥。带 _live 的文件调用真实模型，密钥从环境变量 LLM_API_KEY 读取；没有密钥时回放同目录下 rec 开头的录制响应。

维护者复测时，第 P2 课用到 Git 和 venv，第 02 章使用 FastAPI 和 HTTPX。依赖见 requirements.txt。第 03 章的测试可用 pytest 执行。
