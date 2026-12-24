# AI 工程实战

面向中文开发者的 Python 实践读本。第一版共 8 个静态页面，包含课程目录、3 条岗位路线、13 个面试与排障问题、3 篇试读和本地实验。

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
- src/book.js 保存三篇文章的稳定路径、面试索引、故障索引与岗位路线。修改二级标题顺序时同步检查问题跳转。
- src/pages/[...slug].astro 生成 8 个页面。public 中的样式和脚本供全站共享。labs.mjs 在构建前生成下载包。
- docs 保存课程设计、编写规范及规划历史，部分功能属于后续目标。public/cover.webp 为 AI 生成的原创教学插画。
- 发布前在项目子路径检查深链接和下载。GitHub Pages 只需发布 dist 里面的文件，确保入口是 index.html。源项目无需作为静态内容发布。
