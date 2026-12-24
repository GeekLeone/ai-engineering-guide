// 第 02 章的页内实验：用读者自己的密钥，把正文里的实验二、三、四现场跑一遍。
// 发出去的内容是写死的，读者只能选资料和温度，不能自己输入。
(()=>{
const box=document.getElementById('lab');
if(!box||!window.llm)return;
const el=(tag,cls,text)=>{const node=document.createElement(tag);if(cls)node.className=cls;if(text!=null)node.textContent=text;return node};
const RULE='你是公司的年假助手。只回答一个阿拉伯数字，不要写别的。';
const QUESTION='问题：我入职两年了，今年有几天年假？';
const MATERIALS=[
 {name:'两份资料，没标新旧',text:'资料一：入职满一年，每年有 5 天年假。\n资料二：入职满一年，每年有 10 天年假。\n'},
 {name:'标明哪份现行',text:'资料一（2023 年版，已废止）：入职满一年，每年有 5 天年假。\n资料二（2026 年版，现行）：入职满一年，每年有 10 天年假。\n'}
];
const TIMES=20;
let material=0,temperature=1,busy=false,problem='',candidates=null,counts=null,progress=0;
const messages=()=>[{role:'system',content:RULE},{role:'user',content:MATERIALS[material].text+QUESTION}];
const percent=p=>p>=0.9995?(p>0.99999?'接近 100%':(p*100).toFixed(2)+'%'):p>=0.001?(p*100).toFixed(1)+'%':p>=0.000001?'约百万分之 '+Math.round(p*1e6):'不到百万分之一';

// 模型不支持这个实验要用的参数时，告诉读者怎么办。
const explain=error=>!error.unsupported?error.message:error.unsupported==='logprobs'
 ?error.message+'“问 '+TIMES+' 次”仍然可以用。想看候选的概率，请在“模型设置”里换成 DeepSeek，或者看上面录好的结果。'
 :error.message+'这个实验做不了。请在“模型设置”里换成 DeepSeek，或者直接看上面录好的结果。';

async function look(){
 busy=true;problem='';candidates=null;render();
 try{
  const reply=await window.llm.request(messages(),{temperature:1,max_tokens:8,logprobs:true,top_logprobs:5,exact:true});
  const top=reply.choices?.[0]?.logprobs?.content?.[0]?.top_logprobs;
  if(!top?.length)throw new Error('这家的模型没有返回候选概率。');
  candidates={material,list:top.map(item=>[item.token,Math.exp(item.logprob)])};
 }catch(error){problem=explain(error)}
 busy=false;render();
}
async function sample(){
 busy=true;problem='';counts=null;progress=0;render();
 const tally={},used={material,temperature};
 let failed=null,cursor=0;
 // 四个一组并发，免得一次打出 20 个请求被限流。
 const worker=async()=>{
  while(cursor<TIMES&&!failed){
   cursor++;
   try{
    const answer=(await window.llm.chat(messages(),{temperature:used.temperature,max_tokens:8,exact:true})).trim()||'（空）';
    tally[answer]=(tally[answer]||0)+1;
   }catch(error){failed=error}
   progress++;render();
  }
 };
 await Promise.all([1,2,3,4].map(worker));
 if(failed&&(failed.unsupported||!Object.keys(tally).length))problem=explain(failed);
 else counts={...used,list:Object.entries(tally).sort((a,b)=>b[1]-a[1]),short:failed?'有几次请求失败了，下面只统计了成功的。':''};
 busy=false;render();
}

function bars(rows,total,label){
 const list=el('div','bars');
 for(const [name,value] of rows){
  const row=el('div','');
  const bar=el('i','');bar.style.width=Math.max(value/total*100,0.6)+'%';
  const track=el('span','track');track.append(bar);
  row.append(el('code','',name),track,el('span','num',label(value)));
  list.append(row);
 }
 return list;
}
function render(){
 const config=window.llm.config(),out=[];
 out.push(el('h3','','在这里直接跑一遍'));
 if(!config.key){
  out.push(el('p','','配置好模型密钥，就能在页面里把实验二、三、四现场跑一遍，不用装任何东西。'));
  const go=el('button','btn','配置模型');go.type='button';go.onclick=window.llm.open;out.push(go);
  box.replaceChildren(...out);return;
 }
 out.push(el('p','','请求从你的浏览器直接发给 '+config.name+' 的 '+config.sampler+'，用的是你自己的密钥。看一次候选发 1 个请求，问 '+TIMES+' 次发 '+TIMES+' 个，每个都只有几十个 token。'));
 const pickRow=el('div','row');pickRow.append(el('b','','资料'));
 MATERIALS.forEach((item,i)=>{
  const button=el('button','choice'+(i===material?' on':''),item.name);button.type='button';button.disabled=busy;
  button.setAttribute('aria-pressed',i===material);
  button.onclick=()=>{material=i;render()};pickRow.append(button);
 });
 out.push(pickRow);
 out.push(el('pre','',RULE+'\n\n'+MATERIALS[material].text+QUESTION));
 const tempRow=el('label','row');
 const slider=el('input','');slider.type='range';slider.min=0;slider.max=1.5;slider.step=0.1;slider.value=temperature;slider.disabled=busy;
 const shown=el('span','num',temperature.toFixed(1));
 slider.oninput=()=>{temperature=+slider.value;shown.textContent=temperature.toFixed(1)};
 tempRow.append(el('b','','温度'),slider,shown);
 out.push(tempRow);
 const actions=el('div','row');
 const a=el('button','btn','看第一个 token 的候选');a.type='button';a.disabled=busy;a.onclick=look;
 const b=el('button','btn alt',busy&&progress?'已经问了 '+progress+' / '+TIMES+' 次':'按这个温度问 '+TIMES+' 次');b.type='button';b.disabled=busy;b.onclick=sample;
 actions.append(a,b);out.push(actions);
 const result=el('div','');result.setAttribute('aria-live','polite');
 if(problem)result.append(el('p','bad',problem));
 if(candidates){
  result.append(el('h4','','候选和它们的概率　·　'+MATERIALS[candidates.material].name));
  result.append(bars(candidates.list,1,percent));
  result.append(el('p','fine','这组概率是模型算出来的，和温度滑块无关。同样的资料再看一次，数字基本不变。'));
 }
 if(counts){
  result.append(el('h4','','温度 '+counts.temperature.toFixed(1)+' 问 '+TIMES+' 次　·　'+MATERIALS[counts.material].name));
  result.append(bars(counts.list,TIMES,n=>n+' 次'));
  result.append(el('p','fine',(counts.short?counts.short+' ':'')+'每次都是重新抽签，再问一轮次数会有出入。把温度拖到 0 再问一轮，看出现最多的那个变没变。'));
 }
 out.push(result);
 box.replaceChildren(...out);
}
document.addEventListener('llm-config',()=>{if(!busy)render()});
render();
})();
