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
- src/content/tutor 保存陪练用的提示词。skill.md 是全课通用的规则，改编自 Jane Street 的 socratic-tutor 技能（MIT 许可）。chNN.md 是某一章的陪练材料，列出这一章的能力、要点、常见误解、参考追问和面试题。skill.md 现在是出题规则：模型每次按请求出一道四选一的选择题。有陪练材料的章节，页面末尾会多出“考考自己”，出哪项能力、多难、怎样升降级都由 public/tutor.js 决定，模型只负责出题。模型设置在全站顶栏，逻辑在 public/settings.js。读者只选服务商，每家固定用最便宜的对话模型，清单在该文件的 PROVIDERS 里（2026-12-24 核对：只支持 DeepSeek 和 OpenAI 两家。DeepSeek 用真实密钥测过；OpenAI 只对过官方文档，没有用密钥实测）。加新服务商前先确认三件事：接口允许网页跨域调用、支持 response_format 为 json_object、知道怎么关掉思考模式。本地调试可以在浏览器控制台设置 localStorage 的 llm-base-override 指向假接口。读者的密钥只存在自己的浏览器里，由浏览器直接请求模型服务，本站不经手。
- docs 保存课程设计、编写规范及规划历史，部分功能属于后续目标。public/cover.webp 为 AI 生成的原创教学插画。
- 发布前在项目子路径检查深链接和下载。GitHub Pages 只需发布 dist 里面的文件，确保入口是 index.html。源项目无需作为静态内容发布。
