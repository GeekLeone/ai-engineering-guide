# 维护网站

这些步骤仅供维护者构建静态站。阅读课程请直接打开[首页](../README.md)。

## 本地启动

使用 Node.js 24 与 npm，Python 推荐 3.12。先在项目根目录执行以下命令。

```sh
npm ci
npm run build
python -m http.server 8000 --directory dist
```

打开 http://localhost:8000/ 。阅读页使用平铺的相对路径，可以在项目子路径或解压后打开。预览请使用静态构建产物。开发时运行 npm run dev，若开发服务器未重写 .html 链接，请使用构建预览。

## 本地实验

```sh
cd examples
python -m unittest -v
python ch10.py
python ch13.py
python ch18.py
```

不要求 API Key。实验分别使用模拟制度、确定性决策和临时 SQLite 数据库。网页提供下载和源码查看，未嵌入 Python 解释器。

## 如何维护

- src/content/catalog.json 是课程台账。src/content/ch*.md 保存正文。配套 Python 文件在 examples，构建时从这些文件提取完整源码。
- src/book.js 保存九篇文章的稳定路径、面试索引、故障索引与岗位路线。修改二级标题顺序时同步检查问题跳转。
- src/pages/[...slug].astro 生成 14 个页面。public 中的样式和脚本供全站共享。labs.mjs 在构建前生成下载包。
- src/content/tutor 保存陪练用的提示词。skill.md 是全课通用的规则，改编自 Jane Street 的 socratic-tutor 技能（MIT 许可）：一次只问一个问题，让读者用自己的话回答，答错不直接给答案，按 0 到 5 级记录每项能力；其中“只做这一件事”一节是防护规则，要求模型拒绝与本章无关的请求。chNN.md 是某一章的陪练材料，列出这一章的能力、要点、常见误解、参考追问和面试题；每项能力标题下面的“正文小节：”必须和正文的二级标题一字不差，构建时会核对。
- src/content/quiz/chNN.json 是这一章的固定选择题，不调用模型。每道题写明考哪项能力（skill 是陪练材料里能力的序号，从 0 起）、是不是综合题、四个选项、正确答案的序号，以及每个选项的讲解。错误选项的讲解只说它和什么事实矛盾，不直接说出正确答案，因为读者选错后还要重选一次。
- 有陪练材料的章节，页面会多出三样东西：章末的固定选择题（public/quiz.js，不需要密钥）；右下角的“陪练”按钮和对话面板（public/tutor.js，需要密钥）；src/book.js 的 labs 里登记了的章节，还会在指定小节末尾放一个页内实验（public/labNN.js，需要密钥）。
- 防止读者拿陪练做别的事，靠三层：skill.md 里的防护规则；tutor.js 在每次请求的末尾再附一条系统提醒；页面限制单条输入 600 字、一次回顾最多 80 轮。页内实验发出去的内容是写死的，读者只能选资料和温度。请求用的是读者自己的密钥、从读者自己的浏览器发出，这些防护挡不住存心绕过的人，但那样花的是他自己的钱。
- 模型设置在全站顶栏，逻辑在 public/settings.js。读者只选服务商，每家固定用最便宜的对话模型，清单在该文件的 PROVIDERS 里（2026-12-24 核对：只支持 DeepSeek 和 OpenAI 两家。DeepSeek 用真实密钥测过；OpenAI 只对过官方文档，没有用密钥实测，它最便宜的模型 gpt-6-luna 是推理模型，官方文档没有写明它接不接受自定义温度和 logprobs，其余还在售的型号文档里同样没写，确定支持的 gpt-4o-mini 在 2027-01-14 下线。所以采样实验对 OpenAI 改用 gpt-5.4（PROVIDERS 里的 sampler 字段；按 GPT-5.4 使用指南，reasoning_effort 为 none 时它接受 temperature、top_p 和 logprobs；价格是 luna 的 25 倍，但实验每次只有几十个 token），陪练仍用 gpt-6-luna。这一条来自文档，没有用真实密钥测过，所以保留了被拒时的处理：温度被拒时，陪练去掉温度重发；采样实验被拒时提示读者换成 DeepSeek）。加新服务商前先确认：接口允许网页跨域调用、知道怎么关掉思考模式。本地调试可以在浏览器控制台设置 localStorage 的 llm-base-override 指向假接口。读者的密钥只存在自己的浏览器里，由浏览器直接请求模型服务，本站不经手。
- docs 保存课程设计、编写规范及规划历史，部分功能属于后续目标。public/cover.webp 为 AI 生成的原创教学插画。
- 发布前在项目子路径检查深链接和下载。GitHub Pages 只需发布 dist 里面的文件，确保入口是 index.html。源项目无需作为静态内容发布。
