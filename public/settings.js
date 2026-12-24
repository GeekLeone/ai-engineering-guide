// 全站共用的模型设置。密钥只存在读者自己的浏览器里，请求由浏览器直接发给模型服务。
(()=>{
const dialog=document.getElementById('settings');
if(!dialog)return;
const $=id=>document.getElementById('settings-'+id);
const store={
 get(k){try{return localStorage.getItem(k)}catch{return null}},
 set(k,v){try{localStorage.setItem(k,v)}catch{}},
 del(k){try{localStorage.removeItem(k)}catch{}}
};
// sampling 表示这家的模型确认能调温度、能返回候选概率。没确认的，采样实验照样发请求，被拒时再提示。
// 每家固定用它最便宜的对话模型，读者不用自己选。型号和价格会变，核对日期见 docs/development.md。
// extra 是这家需要额外带上的参数，用来关掉思考模式：出选择题用不着，开着又慢又贵。
const PROVIDERS=[
 {id:'deepseek',name:'DeepSeek',base:'https://api.deepseek.com',model:'deepseek-flash',
  keys:'https://platform.deepseek.com/api_keys',extra:{thinking:{type:'disabled'}},sampling:true},
 // OpenAI 最便宜的是推理模型：长度上限的参数名不同，推理强度要显式设成 none。
 // 采样实验改用 gpt-5.4（sampler）：按 GPT-5.4 使用指南，reasoning_effort 为 none 时
 // 它接受 temperature、top_p 和 logprobs。它比 luna 贵得多，但实验每次只有几十个 token。
 // 这一条没有用真实密钥测过，所以 send 里参数被拒时的处理要留着。
 {id:'openai',name:'OpenAI',base:'https://api.openai.com/v1',model:'gpt-6-luna',
  keys:'https://platform.openai.com/api-keys',sampler:'gpt-5.4',extra:{reasoning_effort:'none'},
  adapt(body){if('max_tokens' in body){body.max_completion_tokens=body.max_tokens;delete body.max_tokens}return body}}
];
const find=id=>PROVIDERS.find(p=>p.id===id)||PROVIDERS[0];
function config(id=store.get('llm-provider')){
 const p=find(id);
 // llm-base-override 只给维护者本地调试用，界面上不提供。
 return {provider:p.id,name:p.name,model:p.model,sampling:!!p.sampling,sampler:p.sampler||p.model,extra:p.extra,keys:p.keys,adapt:p.adapt||(body=>body),
  base:(store.get('llm-base-override')||p.base).replace(/\/+$/,''),key:store.get('llm-key-'+p.id)||''};
}
function explain(status,detail){
 if(status===401||status===403)return '密钥无效，请检查是不是这一家的密钥。';
 if(status===402)return '账户余额不足，请到这家服务的后台充值。';
 if(status===429)return '请求太频繁，稍等一会儿再试。';
 return '模型服务返回错误 '+status+'。'+detail.slice(0,160);
}
// 发一次请求，返回接口给的整份响应。出错时抛出一句读者看得懂的话。
// 有的模型不接受自定义温度。options.exact 为真表示温度不能丢（采样实验）；否则被拒后去掉温度再发一次。
async function send(messages,{exact,...options},use,signal){
 if(!use.key)throw new Error('还没有配置模型密钥。');
 const post=async body=>{
  try{
   return await fetch(use.base+'/chat/completions',{
    method:'POST',signal,
    headers:{'Content-Type':'application/json',Authorization:'Bearer '+use.key},
    body:JSON.stringify(body)
   });
  }catch(error){
   if(error.name==='AbortError')throw error;
   throw new Error('连不上模型服务。请检查网络能不能访问这一家；个别服务在密钥无效时也会这样提示。');
  }
 };
 const model=exact?use.sampler:use.model;
 const body=use.adapt({model,messages,...options,...use.extra});
 let response=await post(body);
 if(response.ok)return response;
 let detail=await response.text();
 if(response.status===400&&'temperature' in body&&/temperature/i.test(detail)){
  if(exact)throw Object.assign(new Error(model+' 不接受自定义温度。'),{unsupported:true});
  delete body.temperature;
  response=await post(body);
  if(response.ok)return response;
  detail=await response.text();
 }
 if(response.status===400&&/logprobs/i.test(detail))throw Object.assign(new Error(model+' 不返回候选概率。'),{unsupported:'logprobs'});
 throw new Error(explain(response.status,detail));
}
async function request(messages,options={},use=config()){
 return (await send(messages,options,use)).json();
}
// 只要回复的文字。
async function chat(messages,options={},use=config()){
 return (await request(messages,options,use)).choices?.[0]?.message?.content||'';
}
// 边生成边返回：每来一段文字就调用一次 onText。
async function stream(messages,options,onText,signal,use=config()){
 const response=await send(messages,{...options,stream:true},use,signal);
 const reader=response.body.getReader(),decoder=new TextDecoder();
 let pending='';
 for(;;){
  const {done,value}=await reader.read();
  if(done)break;
  pending+=decoder.decode(value,{stream:true});
  const lines=pending.split('\n');
  pending=lines.pop();
  for(const line of lines){
   const text=line.trim();
   if(!text.startsWith('data:'))continue;
   const payload=text.slice(5).trim();
   if(payload==='[DONE]')continue;
   let piece;
   try{piece=JSON.parse(payload).choices?.[0]?.delta?.content}catch{continue}
   if(piece)onText(piece);
  }
 }
}
function note(text,kind){$('note').textContent=text;$('note').dataset.kind=kind||'';$('note').hidden=!text}
function show(id){
 const c=config(id);
 $('provider').value=c.provider;
 $('key').value=c.key;
 $('model').textContent=c.model;
 $('keys').href=c.keys;
}
function badge(){
 const ready=!!config().key;
 $('open').dataset.ready=ready?'yes':'no';
 $('open').title=ready?'模型已配置':'还没有配置模型';
}
for(const p of PROVIDERS){const option=document.createElement('option');option.value=p.id;option.textContent=p.name;$('provider').append(option)}
function open(){show(config().provider);note('');dialog.showModal()}
$('open').onclick=open;
$('close').onclick=()=>dialog.close();
dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close()});
$('provider').onchange=()=>{show($('provider').value);note('')};
$('save').onclick=async()=>{
 const use={...config($('provider').value),key:$('key').value.trim()};
 if(!use.key){note('请先填密钥。','bad');return}
 note('正在连接 '+use.name+'……');
 $('save').disabled=true;
 try{
  // 发一个最短的请求，确认密钥能用、模型有回复。
  const text=await chat([{role:'user',content:'请只回复两个字：收到'}],{max_tokens:40},use);
  if(!text.trim())throw new Error('连上了，但模型没有返回内容，请再试一次。');
 }catch(error){
  note(error.message,'bad');
  return;
 }finally{$('save').disabled=false}
 store.set('llm-provider',use.provider);
 store.set('llm-key-'+use.provider,use.key);
 badge();
 note('连接成功，已保存。全站都会用这份配置。','good');
 document.dispatchEvent(new Event('llm-config'));
};
$('clear').onclick=()=>{
 store.del('llm-key-'+$('provider').value);
 show($('provider').value);badge();
 note('这一家的密钥已从这台设备上清除。','good');
 document.dispatchEvent(new Event('llm-config'));
};
badge();
window.llm={config,request,chat,stream,open};
})();
