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
const labs={'04':'换到真实模型上'};
const tutorFor = (file,headings) => {
 if(!existsSync('src/content/tutor/'+file+'.md'))return null;
 const material=read('src/content/tutor/'+file+'.md');
 const skills=[...material.matchAll(/^### \d+\. (.+)\n\n正文小节：(.+)$/gm)].map(([,name,section])=>({name,section,anchor:headings.indexOf(section)+1}));
 for(const s of skills)if(!s.anchor)throw new Error(file+' 的陪练材料里，找不到正文小节：'+s.section);
 const quiz=JSON.parse(read('src/content/quiz/'+file+'.json'));
 quiz.forEach((q,i)=>{if(!skills[q.skill]||q.options.length!==4||q.why.length!==4||!q.options[q.answer])throw new Error(file+' 第 '+(i+1)+' 道固定题格式不对')});
 return {skills,quiz,system:read('src/content/tutor/skill.md').replace(/<!--[\s\S]*?-->\s*/,'')+'\n\n'+material};
};
export const lessons=[
["P1","python-basics","编程起步","统计待审批工单","读完四行文件，找出坏数据。"],
["P2","reproduce","开发工具","复现一次失败测试","用三个工龄样本检验申请条件。"],
["P3","http-sql","数据与网络","一页工单说明什么","读懂分页响应，用 SQL 找到自己的记录。"],
["01", "events", "事件与数据契约", "工单状态为什么倒退了", "按版本核对乱序、重复和缺字段的消息。"],
["02", "ticket-api", "接口与数据库", "同一份申请发来两次", "让数据库判断请求是重试还是新的申请。"],
["03", "async-timeout", "异步与超时", "慢接口影响整条请求", "用两条查询区分等待超时和明确拒绝。"],
["04", "sampling", "模型采样", "温度越低越可靠吗", "用两项候选分数验证调低温度会发生什么。"],
["05", "structured-output", "结构化输出", "合法 JSON 可以直接执行吗", "检查字段与权限，拦下不该由模型决定的动作。"],
["06", "evaluation", "评测与回归", "新版本值得发布吗", "对照两版提示词，找出由对变错的工单。"],
 [10,'rag-debug','RAG 排障','年假为什么算错了','把同一个问题问两次，只换一份手册，找到答错的那一步。','AI 应用'],
 [13,'agent-loop','Agent 执行循环','如何停止重复查询','亲手写一个会停下来的循环，区分重复调用和有效进展。','Agent 开发'],
 [18,'safe-retry','重试与幂等','怎样避免重复工单','让服务端写入成功，再故意丢掉回执，看看下一次重试会发生什么。','AI 后端']
].map(([id,slug,topic,short,desc,role])=>{
 const file='ch'+id,md=read('src/content/'+file+'.md'),source=read('examples/'+file+'.py');
 const title=md.split('\n')[0].slice(2);
 const headings=[];
 const text = md.split('\n---\n')[0].split('\n').slice(3).join('\n');
 const html=marked.parse(text).replace(/<h2>(.*?)<\/h2>/g,(_,h)=>{
 const n=headings.push(h);return '<h2 id="s'+n+'" tabindex="-1"><i>'+String(n).padStart(2,'0')+'</i>'+h+'</h2>'})
 .replaceAll('<table>','<div class="table"><table>').replaceAll('</table>','</table></div>')
 .replace(/<strong>(.*?)<\/strong>/g,(_,s)=>'<strong class="'+(/先想|先猜|？|练习|动手/.test(s)?'ask':s.length>4&&!s.endsWith('。')||s==='生成'||s==='检索'||s==='幂等'?'term':'')+'">'+s+'</strong>')
 .replace(/<pre><code class="language-python">([\s\S]*?)<\/code><\/pre>/g,(_,s)=>block(s.replaceAll('&lt;','<').replaceAll('&gt;','>').replaceAll('&quot;','"').replaceAll('&#39;',"'").replaceAll('&amp;','&'),typeof id==="string"?'Python · 示例':'Python · 节选'));
 const lab=labs[id]?headings.indexOf(labs[id])+1:0;
 if(labs[id]&&!lab)throw new Error(file+' 找不到放实验的小节');
 const page=lab?html.replace('<h2 id="s'+(lab+1)+'"','<section id="lab" class="lab"></section>\n<h2 id="s'+(lab+1)+'"'):html;
 return {id,slug,topic,short,desc,role,title,html:page,lab:!!lab,headings,tutor:tutorFor(file,headings),full:block(source,file+'.py'),output:read('examples/out'+id+'.txt')};
});
function block(s,label){return '<div class="snippet"><div>'+label+'<button class="copy" type="button">复制代码</button></div><pre><code>'+hl.highlight(s,{language:'python'}).value+'</code></pre></div>'}
export const units=["先修课", "第一单元　先让工单服务运行起来", "第二单元　接入模型并建立基线", "第三单元　让答案有证据", "第四单元　从固定流程到自主决策", "第五单元　允许写入之后", "第六单元　上线判断与求职表达", "选修课"];
export function unit(id){return id[0]==='P'?0:id[0]==='E'?7:[3,6,10,15,19,24].findIndex(v=>Number(id)<=v)+1}
export const questions=[
 [10,3,'故障','旧版文件排在了现行制度前面，先查什么？','核对生效日期和版本过滤，再保存真正送进模型的条款。'],
 [10,4,'故障','换成正确资料，答案还是错的','对比旧输入和新输入。检索与生成可能同时出错。'],
 [10,6,'故障','模型原始回复正确，页面却展示了旧答案','沿回复处理和缓存链路向后查，核对请求标识。'],
 [10,7,'面试','搜到正确文档，为什么 AI 还会答错？','分别举出检索、最终输入和输出展示的证据。','How do you isolate retrieval errors from generation errors?'],
 [10,5,'面试','怎么设计一次只改变一个变量的 RAG 实验？','固定模型和指令，替换材料，保留对照和失败样本。','What would you hold constant in this experiment?'],
 [13,4,'故障','工具每次都成功，任务却没有进展','记录已尝试的编号和新增的有效证据，区分两种状态。'],
 [13,3,'故障','查了两次就收齐资料，为什么预算耗尽？','将决策次数和工具访问次数分开，单独核算结束动作。'],
 [13,6,'面试','给循环设置截止时间，能打断阻塞的工具吗？','比较循环检查、客户端超时与取消的实际作用。','What happens if a tool never returns?'],
 [13,7,'面试','每轮调用参数都不同，怎样让 Agent 停止？','结合目标、进展检测与独立的硬预算。','How do you detect a stalled agent?'],
 [18,1,'故障','只点了一次确认，数据库里却有两张工单','按时间对齐前端、工具重试与数据库提交三份记录。'],
 [18,3,'故障','每次请求都有唯一 ID，仍然重复创建','检查重试是否重新生成了业务操作标识。'],
 [18,5,'面试','下游不支持幂等，也查不了结果，怎么办？','说明未知状态和人工对账的边界。','When is it unsafe to retry a request?'],
 [18,6,'面试','为什么不用请求体的哈希值代替幂等键？','考虑两次内容完全一致、意图独立的申请。','Can identical payloads represent different operations?']
];
export const pages={index:'首页',courses:'课程目录',paths:'岗位路线',questions:'面试与排障',labs:'实验室'};
export const routes=[
 ['AI 应用','RAG 与知识库','拿到一条错误回答，定位检索、生成或展示环节。','04–06 → 07–10 → 19–21','一份文档版本对照实验，附原始输入、标准答案和失败复盘。'],
 ['Agent 开发','任务规划与工具调用','独立写出带预算、容错和权限校验的执行循环。','11–15 → 16–19 → 22–24','一张状态图、三条运行轨迹，以及固定流程和自主决策的比较。'],
 ['AI 后端','可靠性与系统设计','让一个审批任务在服务重启、并发与超时后仍能正确恢复。','01–03 → 16–19 → 20–24','一次可复现的重复写入故障，一组并发测试和一份恢复方案。']
];
