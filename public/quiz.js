// 章末的固定选择题。题目写在仓库里，不调用模型，进度记在读者自己的浏览器里。
(()=>{
const box=document.getElementById('quiz');
if(!box)return;
const data=JSON.parse(document.getElementById('quiz-data').textContent);
const $=id=>document.getElementById('quiz-'+id);
const el=(tag,cls,text)=>{const node=document.createElement(tag);if(cls)node.className=cls;if(text!=null)node.textContent=text;return node};
const LETTERS='ABCD';
const total=data.questions.length;
const saveKey='quiz-'+data.id;
// queue 是还没过关的题，按出场顺序排。第一次就选对才算过关，否则排到队尾再来。
const fresh=()=>({queue:data.questions.map((_,i)=>i),passed:[],misses:data.questions.map(()=>0),answered:0,current:null});
let state=fresh();
try{
 const saved=JSON.parse(localStorage.getItem(saveKey));
 if(saved&&saved.misses?.length===total&&saved.queue.length+saved.passed.length===total)state=saved;
}catch{}
const save=()=>{try{localStorage.setItem(saveKey,JSON.stringify(state))}catch{}};
const done=()=>!state.queue.length&&!state.current;

function next(){
 if(!state.queue.length){state.current=null;save();render();return}
 const order=[0,1,2,3];
 for(let i=3;i>0;i--){const j=Math.floor(Math.random()*(i+1));[order[i],order[j]]=[order[j],order[i]]}
 state.current={index:state.queue[0],order,picked:[],closed:false};
 save();render();
 $('card').scrollIntoView({block:'nearest'});
}
function pick(slot){
 const now=state.current;
 if(!now||now.closed||now.picked.includes(slot))return;
 const q=data.questions[now.index];
 now.picked.push(slot);
 const right=now.order[slot]===q.answer,first=now.picked.length===1;
 if(!right&&first)state.misses[now.index]++;
 if(right||!first){
  now.closed=true;state.answered++;
  state.queue.shift();
  if(right&&first)state.passed.push(now.index);else state.queue.push(now.index);
 }
 save();render();
}

function progress(){
 const groups=data.skills.map((skill,i)=>({name:skill.name,list:data.questions.map((q,n)=>n).filter(n=>data.questions[n].skill===i&&!data.questions[n].final)}));
 groups.push({name:'综合题',list:data.questions.map((q,n)=>n).filter(n=>data.questions[n].final)});
 const list=el('ul','skills');
 const here=state.current&&!state.current.closed?state.current.index:-1;
 for(const group of groups){
  if(!group.list.length)continue;
  const item=el('li',group.list.includes(here)?'now':'');
  const dots=el('span','dots');
  for(const n of group.list)dots.append(el('i',state.passed.includes(n)?'on':''));
  item.append(el('span','name',group.name),dots);
  list.append(item);
 }
 return [el('p','sum','过关 '+state.passed.length+' / '+total+' 题'),list];
}
function card(){
 const wrap=el('div','quiz');
 if(done()){
  wrap.append(el('h3','','这一章的题都过关了'));
  const bySkill=data.skills.map((skill,i)=>[data.questions.reduce((sum,q,n)=>sum+(q.skill===i?state.misses[n]:0),0),i]);
  const weak=bySkill.filter(pair=>pair[0]).sort((a,b)=>b[0]-a[0]).slice(0,2);
  if(weak.length){
   wrap.append(el('p','','出错最多的地方，建议回头再看一遍：'));
   const list=el('ul','');
   for(const [n,i] of weak){
    const item=el('li',''),link=el('a','link',data.skills[i].section);
    link.href='#s'+data.skills[i].anchor;
    item.append(data.skills[i].name+'（错了 '+n+' 次）　',link);list.append(item);
   }
   wrap.append(list);
  }else wrap.append(el('p','','每一题都是第一次就选对的。'));
  if(data.tutor)wrap.append(el('p','','想检验自己能不能讲出来，点右下角的“陪练”。'));
  return wrap;
 }
 const now=state.current;
 if(!now){
  wrap.append(el('p','','一共 '+total+' 道选择题。选错了先给提示，让你再选一次；没有一次选对的题，后面还会再出现。'));
  const go=el('button','btn',state.answered?'继续答题':'开始');go.type='button';go.onclick=next;
  wrap.append(go);return wrap;
 }
 const q=data.questions[now.index];
 const again=state.misses[now.index]>0&&!now.picked.length;
 wrap.append(el('small','',(q.final?'综合题':data.skills[q.skill].name)+(again?'　·　再来一次':'')));
 wrap.append(el('p','stem',q.question));
 const options=el('div','options');
 const rightSlot=now.order.indexOf(q.answer);
 now.order.forEach((source,slot)=>{
  const button=el('button','');button.type='button';
  const chosen=now.picked.includes(slot);
  if(chosen)button.classList.add(slot===rightSlot?'right':'wrong');
  else if(now.closed&&slot===rightSlot)button.classList.add('right');
  button.disabled=now.closed||chosen;
  button.append(el('b','',LETTERS[slot]),el('span','',q.options[source]));
  button.onclick=()=>pick(slot);
  options.append(button);
 });
 wrap.append(options);
 const notes=el('div','notes');notes.setAttribute('aria-live','polite');
 for(const slot of now.picked){
  const right=slot===rightSlot,line=el('p',right?'good':'bad');
  line.append(el('b','',LETTERS[slot]+(right?'　对。':'　不对。')),q.why[now.order[slot]]);
  notes.append(line);
 }
 if(now.picked.length&&!now.closed)notes.append(el('p','hint','再想一想，从剩下的选项里重选一次。'));
 if(now.closed){
  if(!now.picked.includes(rightSlot)){
   const line=el('p','good');
   line.append(el('b','','正确答案是 '+LETTERS[rightSlot]+'。'),q.why[q.answer]);
   notes.append(line);
  }
  const rest=[0,1,2,3].filter(slot=>slot!==rightSlot&&!now.picked.includes(slot));
  if(rest.length){
   const more=el('details','');more.append(el('summary','','其余选项为什么不对'));
   for(const slot of rest){const line=el('p','');line.append(el('b','',LETTERS[slot]+'　'),q.why[now.order[slot]]);more.append(line)}
   notes.append(more);
  }
 }
 wrap.append(notes);
 if(now.closed){
  const go=el('button','btn',state.queue.length?'下一题':'看结果');go.type='button';go.onclick=next;
  wrap.append(go);
 }
 return wrap;
}
function render(){
 $('progress').replaceChildren(...progress());
 $('card').replaceChildren(card());
 $('reset').hidden=!state.answered;
}
$('reset').onclick=()=>{state=fresh();try{localStorage.removeItem(saveKey)}catch{}render()};
render();
})();
