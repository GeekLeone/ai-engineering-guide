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
// 每家固定用它最便宜的对话模型，读者不用自己选。型号和价格会变，核对日期见 docs/development.md。
// extra 是这家需要额外带上的参数，用来关掉思考模式：出选择题用不着，开着又慢又贵。
const PROVIDERS=[
 {id:'deepseek',name:'DeepSeek',base:'https://api.deepseek.com',model:'deepseek-flash',
  keys:'https://platform.deepseek.com/api_keys',extra:{thinking:{type:'disabled'}}},
 // OpenAI 最便宜的是推理模型：长度上限的参数名不同，不接受自定义温度，推理强度要显式设成 none。
 {id:'openai',name:'OpenAI',base:'https://api.openai.com/v1',model:'gpt-6-luna',
  keys:'https://platform.openai.com/api-keys',extra:{reasoning_effort:'none'},
  adapt(body){if('max_tokens' in body){body.max_completion_tokens=body.max_tokens;delete body.max_tokens}delete body.temperature;return body}}
];
const find=id=>PROVIDERS.find(p=>p.id===id)||PROVIDERS[0];
function config(id=store.get('llm-provider')){
 const p=find(id);
 // llm-base-override 只给维护者本地调试用，界面上不提供。
 return {provider:p.id,name:p.name,model:p.model,extra:p.extra,keys:p.keys,adapt:p.adapt||(body=>body),
  base:(store.get('llm-base-override')||p.base).replace(/\/+$/,''),key:store.get('llm-key-'+p.id)||''};
}
function explain(status,detail){
 if(status===401||status===403)return '密钥无效，请检查是不是这一家的密钥。';
 if(status===402)return '账户余额不足，请到这家服务的后台充值。';
 if(status===429)return '请求太频繁，稍等一会儿再试。';
 return '模型服务返回错误 '+status+'。'+detail.slice(0,160);
}
// 发一次请求，返回模型回复的文字。出错时抛出一句读者看得懂的话。
async function chat(messages,options={},use=config()){
 if(!use.key)throw new Error('还没有配置模型密钥。');
 let response;
 try{
  response=await fetch(use.base+'/chat/completions',{
   method:'POST',
   headers:{'Content-Type':'application/json',Authorization:'Bearer '+use.key},
   body:JSON.stringify(use.adapt({model:use.model,messages,...options,...use.extra}))
  });
 }catch{
  throw new Error('连不上模型服务。请检查网络能不能访问这一家；个别服务在密钥无效时也会这样提示。');
 }
 if(!response.ok)throw new Error(explain(response.status,await response.text()));
 const reply=await response.json();
 return reply.choices?.[0]?.message?.content||'';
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
  // 用和出题一样的方式试一次：能连上、能按要求输出 JSON，才算配置成功。
  const text=await chat([{role:'user',content:'请输出一个 JSON 对象，里面只有一个字段 ok，值为 true。'}],{max_tokens:40,response_format:{type:'json_object'}},use);
  if(JSON.parse(text.replace(/^```(?:json)?\s*|\s*```$/g,''))?.ok!==true)throw 0;
 }catch(error){
  note(error instanceof Error&&!(error instanceof SyntaxError)?error.message:'连上了，但这家的模型没有按要求输出，暂时不能用来出题。','bad');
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
window.llm={config,chat,open};
})();
