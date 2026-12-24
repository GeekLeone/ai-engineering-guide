# 技术与托管方案

## 一个账号如何保留多个网站

| 用途 | 仓库名示例 | 默认地址 |
|---|---|---|
| 个人主页或已有博客 | `username.github.io` | `https://username.github.io/` |
| AI 工程教程 | `ai-engineering-guide` | `https://username.github.io/ai-engineering-guide/` |
| 另一个独立项目 | `python-labs` | `https://username.github.io/python-labs/` |

每个账号最多一个个人或组织站，每个仓库最多一个项目站。一个站点内可以有多篇文章。表中名称是示例。若账户主页绑定自定义域名，公开项目站默认可能沿用该域名加仓库路径。以仓库 Settings → Pages 显示的最终网址为准。不要修改已有博客仓库或它的 DNS。

## 首版技术建议

建议使用 Astro 静态构建、Markdown 正文、少量原生 JavaScript 及 GitHub Actions。理由是文章为主，目录、岗位路线和面试索引可以从同一份内容构建。首版无须登录、业务数据库或常驻 Python 服务。样章的独立 HTML 作为视觉参照，正式内容用 Markdown 和单独的 Python 文件维护。现有 Python 示例可以在本地运行，在线执行仍是后续功能。

| 建议目录 | 存放什么 |
|---|---|
| src/content/lessons | 每一章的 Markdown、标题、前置和学习目标 |
| src/data | 单元、路线、面试题与章节关联 |
| src/layouts、src/components | 统一阅读布局与少量可复用组件 |
| examples | Python 实验、模拟数据、测试、输出 |
| public | 已授权的静态资源与审核过的下载包 |
| tests | 路径、内容、可访问性和浏览器测试 |
| .github/workflows | 检查、静态构建与获准后的部署流程 |

### 项目路径是第一项技术验收

站点根域名与路径前缀分开配置。教学站挂在 `/ai-engineering-guide/` 时，写死 `/assets/...` 会把资源指向个人主页根目录。统一由路径工具生成站内 URL，覆盖文章链接、搜索索引、插图、下载、Worker 与运行时资源。课程 ID 与稳定的英文 slug 单独存放，调整目录编号不改变文章地址。迁移时保留旧入口映射。

验证时把静态产物分别挂在根路径和示例仓库子路径。直接刷新任意文章、从嵌套页面下载代码、通过带锚点链接打开某节，均应成功。不能仅在开发服务器首页跑通。构建产物只部署 dist 目录。若只临时展示现有单文件，放到选定发布目录并命名 index.html 即可。

### Python 分三种使用方式

| 方式 | 适用内容 | 第一版决策 |
|---|---|---|
| 本地 Python | 所有现有实验、线程、SQLite、服务端项目 | 优先支持。提供源码、测试与预期输出 |
| 浏览器 Pyodide | 依赖少、结果可验证的短实验 | 先试第 10 章，再试第 13 章。逐例测试后开放 |
| 独立服务或本地 API | 真实模型、密钥、数据库服务、后台任务 | 单独评估成本与数据边界，不随 Pages 发布 |

GitHub Pages 只托管静态结果。Actions 中运行测试与访客在线运行代码是两个过程。Pyodide 放在 Worker 中按需加载，避免占住阅读界面。Worker 用于调度和中断，不能把它当成任意代码的安全隔离。第一轮只开放固定程序和受控输入。若允许自由编辑，先评估隔离来源、网络访问、资源消耗和数据边界。

运行状态至少区分尚未加载、加载中、运行中、完成、失败与已停止。停止后重建执行环境，支持重置。加载遥远资源失败时，保留本地命令和预先录制的示例输出，并明确标注。第 18 章涉及多线程竞争与文件数据库，默认只提供本地复现，避免把简化演示说成等价的并发实验。

### 上线边界

- 不在客户端、公开仓库、浏览器存储、构建日志或静态产物中放置模型服务密钥。公开示例使用合成数据。读者运行的代码和输入默认不上传。
- 首版服务于免费学习。已发布的 Pages 站点上限 1 GB，每月带宽软限制 100 GB。大模型权重和大视频另作安排。若后续以交易或商业 SaaS 为主，规划独立托管。
- 正式部署前确定仓库、账号、公开范围和许可。保留上一版可发布提交。发布后检查首页、深链接、移动端与下载，故障时从上一个通过验收的提交重新构建。

## 依据与后续复核

2026-12-23 查阅。实际搭建时按所选版本复核配置和依赖锁文件。

- [GitHub Pages 的站点类型与网址](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)
- [首页文件与服务端语言限制](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site)
- [自定义域名的继承](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/about-custom-domains-and-github-pages)
- [GitHub Pages 使用限制](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)
- [Astro 部署至 GitHub Pages](https://docs.astro.build/en/guides/deploy/github/)
- [Pyodide 在 Web Worker 中运行](https://pyodide.org/en/stable/usage/webworker.html)
