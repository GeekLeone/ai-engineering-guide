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
const DEFAULTS={base:'https://api.deepseek.com',model:'deepseek-flash'};
function config(){
 return {
  key:store.get('llm-key')||'',
  base:(store.get('llm-base')||DEFAULTS.base).replace(/\/+$/,''),
  model:store.get('llm-model')||DEFAULTS.model
 };
}
function explain(status,detail){
 if(status===401)return '密钥无效，请检查后重新保存。';
 if(status===402)return '账户余额不足，请到模型服务的后台充值。';
 if(status===429)return '请求太频繁，稍等一会儿再试。';
 return '模型服务返回错误 '+status+'。'+detail.slice(0,160);
}
// 发一次请求，返回模型回复的文字。出错时抛出一句读者看得懂的话。
async function chat(messages,options={},use=config()){
 if(!use.key)throw new Error('还没有配置模型密钥。');
 const body={model:use.model,messages,...options};
 // DeepSeek 默认开着思考模式，回复慢而且温度不生效，这里关掉。
 if(use.base.includes('deepseek'))body.thinking={type:'disabled'};
 let response;
 try{
  response=await fetch(use.base+'/chat/completions',{
   method:'POST',
   headers:{'Content-Type':'application/json',Authorization:'Bearer '+use.key},
   body:JSON.stringify(body)
  });
 }catch{
  throw new Error('连不上模型服务。请检查网络和接口地址；有些服务不允许网页直接调用。');
 }
 if(!response.ok)throw new Error(explain(response.status,await response.text()));
 const reply=await response.json();
 return reply.choices?.[0]?.message?.content||'';
}
function refresh(){
 const c=config();
 $('key').value=c.key;$('base').value=c.base;$('model').value=c.model;
 $('open').dataset.ready=c.key?'yes':'no';
 $('open').title=c.key?'模型已配置':'还没有配置模型';
}
function note(text,kind){$('note').textContent=text;$('note').dataset.kind=kind||'';$('note').hidden=!text}
function typed(){
 return {
  key:$('key').value.trim(),
  base:($('base').value.trim()||DEFAULTS.base).replace(/\/+$/,''),
  model:$('model').value.trim()||DEFAULTS.model
 };
}
function open(){refresh();note('');dialog.showModal()}
$('open').onclick=open;
$('close').onclick=()=>dialog.close();
dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close()});
$('save').onclick=async()=>{
 const c=typed();
 if(!c.key){note('请先填密钥。','bad');return}
 note('正在连接模型……');
 $('save').disabled=true;
 try{
  await chat([{role:'user',content:'回复“好”。'}],{max_tokens:4},c);
 }catch(error){
  note(error.message,'bad');return;
 }finally{$('save').disabled=false}
 store.set('llm-key',c.key);
 if(c.base!==DEFAULTS.base)store.set('llm-base',c.base);else store.del('llm-base');
 if(c.model!==DEFAULTS.model)store.set('llm-model',c.model);else store.del('llm-model');
 refresh();
 note('连接成功，已保存。全站都会用这份配置。','good');
 document.dispatchEvent(new Event('llm-config'));
};
$('clear').onclick=()=>{
 store.del('llm-key');refresh();
 note('密钥已从这台设备上清除。','good');
 document.dispatchEvent(new Event('llm-config'));
};
refresh();
window.llm={config,chat,open};
})();
