// 章末的选择题陪练。题目由模型按读者的表现现出，进度记在读者自己的浏览器里。
(()=>{
const box=document.getElementById('tutor');
if(!box||!window.llm)return;
const data=JSON.parse(document.getElementById('tutor-data').textContent);
const $=id=>document.getElementById('tutor-'+id);
const el=(tag,cls,text)=>{const node=document.createElement(tag);if(cls)node.className=cls;if(text!=null)node.textContent=text;return node};
const TARGET=2;   // 每项能力要第一次就答对的题数
const FINALS=3;   // 全部过关后的综合题数
const LETTERS='ABCD';
const saveKey='tutor-quiz-'+data.id;
const fresh=()=>({levels:data.skills.map(()=>0),misses:data.skills.map(()=>0),asked:data.skills.map(()=>[]),count:0,finals:0,finalSkills:null,followup:null,current:null,done:false});
let state=fresh();
try{const saved=JSON.parse(localStorage.getItem(saveKey));if(saved&&saved.levels?.length===data.skills.length)state=saved}catch{}
let loading=false,problem='',ahead=null;
const save=()=>{try{localStorage.setItem(saveKey,JSON.stringify(state))}catch{}};

// 下一题考哪项能力、多难。
function plan(){
 if(state.followup)return {skill:state.followup.skill,difficulty:1,followup:state.followup};
 const open=state.levels.map((level,i)=>[level,state.asked[i].length,i]).filter(([level])=>level<TARGET);
 if(open.length){
  state.finalSkills=null;state.finals=0;
  open.sort((a,b)=>a[0]-b[0]||a[1]-b[1]||a[2]-b[2]);
  return {skill:open[0][2],difficulty:open[0][0]+1};
 }
 if(!state.finalSkills)state.finalSkills=state.misses.map((n,i)=>[n,i]).sort((a,b)=>b[0]-a[0]||a[1]-b[1]).slice(0,FINALS).map(pair=>pair[1]);
 return {skill:state.finalSkills[state.finals],difficulty:3,final:true};
}

function valid(q){
 return q&&typeof q.question==='string'&&q.question.trim()
  &&Array.isArray(q.options)&&q.options.length===4&&q.options.every(o=>typeof o==='string'&&o.trim())
  &&Array.isArray(q.why)&&q.why.length===4&&q.why.every(w=>typeof w==='string')
  &&Number.isInteger(q.answer)&&q.answer>=0&&q.answer<4&&new Set(q.options).size===4;
}
async function ask(step){
 const request={skill:data.skills[step.skill].name,difficulty:step.difficulty,avoid:state.asked[step.skill].slice(-6)};
 if(step.followup)request.followup={question:step.followup.question,chosen:step.followup.chosen};
 const messages=[{role:'system',content:data.system},{role:'user',content:JSON.stringify(request)}];
 for(let attempt=0;attempt<2;attempt++){
  const text=await window.llm.chat(messages,{temperature:0.5,max_tokens:900,response_format:{type:'json_object'}});
  let q;
  try{q=JSON.parse(text.replace(/^```(?:json)?\s*|\s*```$/g,''))}catch{continue}
  if(!valid(q))continue;
  // 打乱选项顺序，免得正确答案总在同一个位置。
  const order=[0,1,2,3];
  for(let i=3;i>0;i--){const j=Math.floor(Math.random()*(i+1));[order[i],order[j]]=[order[j],order[i]]}
  return {skill:step.skill,difficulty:step.difficulty,final:!!step.final,followup:!!step.followup,question:q.question.trim(),
   options:order.map(i=>q.options[i].trim()),why:order.map(i=>q.why[i].trim()),answer:order.indexOf(q.answer),picked:[],closed:false};
 }
 throw new Error('模型这次出的题格式不对，请再试一次。');
}
async function next(){
 if(loading||state.done)return;
 if(!window.llm.config().key){render();return}
 // 上一题答完时已经在后台要了下一题，这里直接取，省掉等待。
 const waiting=ahead;ahead=null;
 const step=waiting?waiting.step:plan();
 loading=true;problem='';state.current=null;render();
 try{
  let q=null;
  if(waiting)try{q=await waiting.promise}catch{}
  state.current=q||await ask(step);
  state.count++;
  state.asked[step.skill].push(state.current.question);
  state.followup=null;
 }catch(error){problem=error.message}
 loading=false;save();render();
 $('card').scrollIntoView({block:'nearest'});
}
function pick(index){
 const q=state.current;
 if(!q||q.closed||q.picked.includes(index))return;
 q.picked.push(index);
 const right=index===q.answer,first=q.picked.length===1;
 if(right){
  q.closed=true;
  if(first){
   if(q.final){state.finals++;if(state.finals>=FINALS)state.done=true}
   else state.levels[q.skill]=Math.min(TARGET,state.levels[q.skill]+1);
  }
 }else{
  if(first)state.misses[q.skill]++;
  if(q.final||!first){
   // 综合题第一次就错，或普通题两次都错：这项能力退一级，下一题针对这个误解再考。
   q.closed=true;
   state.levels[q.skill]=Math.max(0,Math.min(state.levels[q.skill],TARGET)-1);
   state.followup={skill:q.skill,question:q.question,chosen:q.options[q.picked[0]]};
  }
 }
 save();render();
 if(q.closed&&!state.done){
  const step=plan(),promise=ask(step);
  promise.catch(()=>{});
  ahead={step,promise};
 }
}

function progress(){
 const total=data.skills.length*TARGET+FINALS;
 const have=state.levels.reduce((a,b)=>a+b,0)+(state.done?FINALS:state.finals);
 const list=el('ul','skills');
 data.skills.forEach((skill,i)=>{
  const item=el('li',state.current&&!state.current.closed&&state.current.skill===i?'now':'');
  const bar=el('span','dots');
  for(let n=0;n<TARGET;n++)bar.append(el('i',n<state.levels[i]?'on':''));
  item.append(el('span','name',skill.name),bar);
  list.append(item);
 });
 const head=el('p','sum','已完成 '+Math.round(have/total*100)+'%　·　答了 '+state.count+' 题');
 return [head,list];
}
function card(){
 const wrap=el('div','quiz');
 if(!window.llm.config().key){
  wrap.append(el('p','','要先配置一次模型，之后全站都能用。'));
  const go=el('button','btn','配置模型');go.type='button';go.onclick=window.llm.open;
  wrap.append(go);return wrap;
 }
 if(loading){wrap.append(el('p','wait','正在出题……'));return wrap}
 if(problem){
  wrap.append(el('p','bad',problem));
  const again=el('button','btn','再试一次');again.type='button';again.onclick=next;
  wrap.append(again);return wrap;
 }
 if(state.done&&!state.current){
  wrap.append(el('h3','','这一章过关了'));
  const weak=state.misses.map((n,i)=>[n,i]).filter(pair=>pair[0]).sort((a,b)=>b[0]-a[0]).slice(0,2);
  if(weak.length){
   wrap.append(el('p','','一共答了 '+state.count+' 题。出错最多的地方，建议回头再看一遍：'));
   const list=el('ul','');
   for(const [n,i] of weak){
    const item=el('li',''),link=el('a','link',data.skills[i].section);
    link.href='#s'+data.skills[i].anchor;
    item.append(data.skills[i].name+'（错了 '+n+' 次）　',link);list.append(item);
   }
   wrap.append(list);
  }else wrap.append(el('p','','一共答了 '+state.count+' 题，没有一题是第一次选错的。'));
  return wrap;
 }
 const q=state.current;
 if(!q){
  wrap.append(el('p','','每次一道选择题。选错了先给提示，让你再选一次。'));
  const go=el('button','btn',state.count?'继续答题':'开始');go.type='button';go.onclick=next;
  wrap.append(go);return wrap;
 }
 const kind=q.final?'综合题':q.followup?'换个角度再考':['','基础','应用','综合题'][q.difficulty];
 wrap.append(el('small','','第 '+state.count+' 题　·　'+data.skills[q.skill].name+'　·　'+kind));
 wrap.append(el('p','stem',q.question));
 const options=el('div','options');
 q.options.forEach((text,i)=>{
  const button=el('button','');button.type='button';
  const chosen=q.picked.includes(i);
  if(chosen)button.classList.add(i===q.answer?'right':'wrong');
  else if(q.closed&&i===q.answer)button.classList.add('right');
  button.disabled=q.closed||chosen;
  button.append(el('b','',LETTERS[i]),el('span','',text));
  button.onclick=()=>pick(i);
  options.append(button);
 });
 wrap.append(options);
 const notes=el('div','notes');notes.setAttribute('aria-live','polite');
 for(const i of q.picked){
  const right=i===q.answer;
  const line=el('p',right?'good':'bad');
  line.append(el('b','',LETTERS[i]+(right?'　对。':'　不对。')),q.why[i]);
  notes.append(line);
 }
 if(q.picked.length&&!q.closed)notes.append(el('p','hint','再想一想，从剩下的选项里重选一次。'));
 if(q.closed&&!q.picked.includes(q.answer)){
  const line=el('p','good');
  line.append(el('b','','正确答案是 '+LETTERS[q.answer]+'。'),q.why[q.answer]);
  notes.append(line);
 }
 if(q.closed){
  const rest=[0,1,2,3].filter(i=>i!==q.answer&&!q.picked.includes(i));
  if(rest.length){
   const more=el('details','');more.append(el('summary','','其余选项为什么不对'));
   for(const i of rest){const line=el('p','');line.append(el('b','',LETTERS[i]+'　'),q.why[i]);more.append(line)}
   notes.append(more);
  }
 }
 wrap.append(notes);
 if(!q.closed||!state.done){
  // 模型偶尔会出有毛病的题，给读者一个不扣分的出口。
  const skip=el('button','link skip','这题有问题，换一道');skip.type='button';
  skip.onclick=()=>{if(!q.closed){state.followup=null;ahead=null}next()};
  wrap.append(skip);
 }
 if(q.closed){
  const go=el('button','btn',state.done?'看结果':'下一题');go.type='button';
  go.onclick=()=>{if(state.done){state.current=null;save();render()}else next()};
  wrap.append(go);
 }
 return wrap;
}
function render(){
 const view=card();
 $('progress').replaceChildren(...progress());
 $('card').replaceChildren(view);
 $('reset').hidden=!state.count;
}
$('reset').onclick=()=>{state=fresh();problem='';ahead=null;try{localStorage.removeItem(saveKey)}catch{}render()};
document.addEventListener('llm-config',()=>{ahead=null;render()});
render();
})();
