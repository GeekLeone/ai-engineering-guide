import { readFileSync, existsSync } from 'node:fs';
import { marked } from 'marked';
import hl from 'highlight.js/lib/core';
import python from 'highlight.js/lib/languages/python';
import catalog from './content/catalog.json';
hl.registerLanguage('python',python);
export {catalog};
// Windows 上检出的文件是 CRLF 换行，统一成 LF，否则章末导航切不掉、会带着失效链接进页面。
const read = file => readFileSync(file,'utf8').replaceAll('\r\n','\n');
// 有陪练材料的章节，把通用规则和本章材料拼成一份系统提示词。
// 有页内实验的章：实验放在哪一节的末尾。脚本是 public/lab<编号>.js。
const labs={'02':'换到真实模型上'};
const tutorFor = (file,headings) => {
 if(!existsSync('src/content/tutor/'+file+'.md'))return null;
 const material=read('src/content/tutor/'+file+'.md');
 const skills=[...material.matchAll(/^### \d+\. (.+)\n\n正文小节：(.+)$/gm)].map(([,name,section])=>({name,section,anchor:headings.indexOf(section)+1}));
 for(const s of skills)if(!s.anchor)throw new Error(file+' 的陪练材料里，找不到正文小节：'+s.section);
 const quiz=JSON.parse(read('src/content/quiz/'+file+'.json'));
 quiz.forEach((q,i)=>{if(!skills[q.skill]||q.options.length!==4||q.why.length!==4||!q.options[q.answer])throw new Error(file+' 第 '+(i+1)+' 道固定题格式不对')});
 return {skills,quiz,system:read('src/content/tutor/skill.md').replace(/<!--[\s\S]*?-->\s*/,'')+'\n\n'+material};
};
// 顺序：主线里有稿子的章在前，编程基础在后。最后一项是岗位方向，只有三篇专题试读有。
export const lessons=[
["01", "first-call", "第一次调用模型", "模型为什么不记得上一句", "聊六轮，看每一轮实际发了什么、花了多少。"],
["02", "sampling", "模型如何生成回答", "温度越低越可靠吗", "用两项候选分数验证调低温度会发生什么。"],
["03", "structured-output", "提示词与结构化输出", "合法 JSON 可以直接执行吗", "检查字段与权限，拦下不该由模型决定的动作。"],
["04", "evaluation", "第一套评测", "新版本值得发布吗", "对照两版提示词，找出由对变错的工单。"],
["05", "indexing", "从文档到索引", "新文件进了库，为什么还答旧的", "把三份制度切块入库，更新一份，看不同日期查到哪一版。"],
["06", "retrieval", "检索与重排", "一字不差的编号为什么搜不到", "同一批问题用关键词、向量、混合三种办法检索，看各自漏了什么。"],
["07", "rag-debug", "引用、拒答与错误归因", "资料对了为什么还答错", "只换资料判断错在哪一步，把事实交给程序算，给回答挂上出处并核对。", "AI 应用"],
["08", "tool-calling", "工具调用", "它说查了，真的查了吗", "给助手接上查工单的工具，看模型提出的调用哪些该执行、哪些该拦下。"],
["09", "agent-loop", "手写 Agent Loop", "怎么让它停下来", "不用框架写出决定、执行、观察的循环，注入四种故障，看它能不能自己停。", "Agent 开发"],
["10", "context-memory", "上下文与记忆", "它为什么忘了开头的话", "把一段 30 轮的对话用五种办法管理，看哪种忘了、哪种记错了。", "Agent 开发"],
["11", "workflow-vs-agent", "工作流还是 Agent", "固定流程还要交给模型吗", "同一批权限申请，固定流程和 Agent 各办三遍，比对错、请求数、token 和耗时。", "Agent 开发"],
["12", "mcp-skills", "MCP 与 Skills", "工具和步骤怎样复用", "手写一个最小的 MCP 服务端和 Skills 加载器，量一量工具和 Skill 变多之后的开销。", "Agent 开发"],
["13", "permissions-injection", "权限、审批与提示注入", "文档里的指令它会照做吗", "在真实模型上试七种注入写法，再搭四道不靠模型自觉的防线。", "AI 后端"],
["14",'safe-retry','超时与重复写入','怎样避免重复工单','让服务端写入成功，再故意丢掉回执，看看下一次重试会发生什么。','AI 后端'],
["15", "long-tasks", "长任务与恢复", "重启之后从哪接着做", "让任务在等审批时重启、让同一条事件来两次、让两个进程抢同一个任务。", "AI 后端"],
["16", "tracing-cost", "追踪、延迟与成本", "40 秒用在哪了", "给每一步计时，实测流式首字时间、不同并发下的 P95 和每个成功任务的费用。", "AI 后端"],
["17", "regression-release", "回归与发布", "上周的结论还算数吗", "一套验收题跑三个版本：平均分更高的那个越权了 12 次，换更强的模型也要重新验收。", "AI 后端"],
["18", "system-design", "系统设计与项目答辩", "流量涨十倍先保护谁", "用实测的耗时算各环节的占用率，找最先顶不住的一环；故障域、降级，以及怎样用数据讲项目。", "AI 后端"],
["E1", "framework", "用框架重写", "手写的还要换成框架吗", "把手写的固定流程、循环和等审批搬到 LangGraph 上重跑，看框架替你做了什么、又让你看不见什么。"],
["E2", "multi-agent", "多 Agent", "拆成几个会更好吗", "同一批查制度的问题交给一个 Agent 和一组 Agent，比结果、耗时和费用；失败的分支怎么留记录，资料矛盾听谁的。"],
["E3", "knowledge-base", "企业知识库", "权限收回了为什么还答得出", "跟着一张限定项目组可见的报价表：表格怎么切、改了怎么增量更新、权限收回和删除之后缓存和对话历史里还剩什么。"],
["E4", "model-gateway", "模型网关", "服务商出故障时怎么办", "给租户分额度、按任务选模型、管住超时、模拟一次三十分钟的服务商故障；再看换了模型之后工具调用哪里会变。"],
["M1", "attention", "Transformer 与注意力", "每个词怎么看到别的词", "用 NumPy 手写一层自注意力，再一样一样拆：换词、去掉根号、去掉位置、加上掩码。"],
["M2", "finetune-lora", "训练、微调与 LoRA", "该微调还是改提示词", "从一张表看训练在做什么，再在小矩阵上手写 LoRA，和全量微调比参数量和效果。"],
["M3", "inference", "推理与部署", "为什么有的服务又快又便宜", "算 KV Cache 省了多少、显存要多少、量化丢多少精度；实测缓存和思考模式各花多少钱。"],
["M4", "vision", "看图的模型", "1,230 为什么读成 1,280", "把一张采购单缩成不同大小让真实模型读，看它从哪开始读错、编造，再用程序核对拦下。"],
["M5", "text-to-image", "文生图", "为什么每次都不一样", "在平面上训练一个极小的扩散模型，看种子、采样步数和引导强度各自在调什么。"],
["P1","python-basics","编程起步","统计待审批工单","读完四行文件，找出坏数据。"],
["P2","reproduce","开发工具","复现一次失败测试","用三个工龄样本检验申请条件。"],
["P3","http-sql","数据与网络","一页工单说明什么","读懂分页响应，用 SQL 找到自己的记录。"],
["P4", "events", "事件与数据契约", "工单状态为什么倒退了", "按版本核对乱序、重复和缺字段的消息。"],
["P5", "ticket-api", "接口与数据库", "同一份申请发来两次", "让数据库判断请求是重试还是新的申请。"],
["P6", "async-timeout", "异步与超时", "慢接口影响整条请求", "用两条查询区分等待超时和明确拒绝。"]
].map(([id,slug,topic,short,desc,role])=>{
 const file='ch'+id,md=read('src/content/'+file+'.md'),source=read('examples/'+file+'.py');
 const title=md.split('\n')[0].slice(2);
 const headings=[];
 // 章末导航在最后一条分隔线之后。正文的代码块里也可能有 --- ，所以只切掉最后一段。
 const text = md.slice(0, md.lastIndexOf('\n---\n')).split('\n').slice(3).join('\n');
 const html=marked.parse(text).replace(/<h2>(.*?)<\/h2>/g,(_,h)=>{
 const n=headings.push(h);return '<h2 id="s'+n+'" tabindex="-1"><i>'+String(n).padStart(2,'0')+'</i>'+h+'</h2>'})
 .replaceAll('<table>','<div class="table"><table>').replaceAll('</table>','</table></div>')
 .replace(/<strong>(.*?)<\/strong>/g,(_,s)=>'<strong class="'+(/先想|先猜|？|练习|动手/.test(s)?'ask':s.length>4&&!s.endsWith('。')||s==='生成'||s==='检索'||s==='幂等'?'term':'')+'">'+s+'</strong>')
 .replace(/<pre><code class="language-python">([\s\S]*?)<\/code><\/pre>/g,(_,s)=>block(s.replaceAll('&lt;','<').replaceAll('&gt;','>').replaceAll('&quot;','"').replaceAll('&#39;',"'").replaceAll('&amp;','&'),role?'Python · 节选':'Python · 示例'));
 const lab=labs[id]?headings.indexOf(labs[id])+1:0;
 if(labs[id]&&!lab)throw new Error(file+' 找不到放实验的小节');
 const page=lab?html.replace('<h2 id="s'+(lab+1)+'"','<section id="lab" class="lab"></section>\n<h2 id="s'+(lab+1)+'"'):html;
 return {id,slug,topic,short,desc,role,title,html:page,lab:!!lab,headings,tutor:tutorFor(file,headings),full:block(source,file+'.py'),output:read('examples/out'+id+'.txt')};
});
function block(s,label){return '<div class="snippet"><div>'+label+'<button class="copy" type="button">复制代码</button></div><pre><code>'+hl.highlight(s,{language:'python'}).value+'</code></pre></div>'}
export const units=["模型调用基础", "RAG：让回答有依据", "工具调用与 Agent", "上线：权限、可靠性与发布", "系统设计与面试", "进阶专题：框架、多 Agent、知识库、网关", "模型知识", "编程基础"];
// 章节在页面上怎么称呼：主线叫“第 02 章”，编程基础叫“编程基础 P1”。
export const label=id=>id[0]==='P'?'编程基础 '+id:id[0]==='M'?'模型知识 '+id:id[0]==='E'?'进阶专题 '+id:'第 '+id+' 章';
export function unit(id){return id[0]==='P'?7:id[0]==='M'?6:id[0]==='E'?5:[4,7,12,17,18].findIndex(v=>Number(id)<=v)}
// 面试题和线上故障，按热度排好了序。来源和排序依据见 docs/research。
export const questions=JSON.parse(read('src/content/questions.json'));
// 基础自测：仓库根目录的 diagnosis.md，站内另成一页。链接换成站内地址。
export const selfcheck=marked.parse(read('diagnosis.md').replace(/^# .*\n/,'').replace(/\[回课程目录\]\(README\.md\)\s*/,'')).replace(/href="src\/content\/ch(\w+)\.md"/g,(_,id)=>'href="./'+lessons.find(x=>String(x.id)===id).slug+'.html"').replaceAll('<table>','<div class="table"><table>').replaceAll('</table>','</table></div>');
export const pages={index:'首页',courses:'课程目录',paths:'岗位路线',questions:'面试与排障',labs:'实验室'};
export const routes=[
 ['AI 应用','RAG 与知识库','拿到一条错误回答，说清它错在检索、生成还是展示，并拿出证据。','01–07、16、17','一份文档版本对照实验，附原始输入、标准答案和失败复盘。'],
 ['Agent 开发','任务规划与工具调用','在白板上写出执行循环，解释它怎样停止、怎样恢复、权限卡在哪里。','01–04、08–15','一张状态图、三条运行轨迹，以及固定流程和自主决策的比较。'],
 ['AI 后端','可靠性与系统设计','画出跨服务故障的时序图，讲清幂等、限流和容量估算。','01–04、08、13–18','一次可复现的重复写入故障，一组并发测试和一份恢复方案。']
];
