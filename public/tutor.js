// 章节页的陪练对话。密钥只存在读者自己的浏览器里，请求由浏览器直接发给模型服务。
(()=>{
const box=document.getElementById('tutor');
if(!box)return;
const data=JSON.parse(document.getElementById('tutor-data').textContent);
const $=id=>document.getElementById('tutor-'+id);
const store={
 get(k){try{return localStorage.getItem(k)}catch{return null}},
 set(k,v){try{localStorage.setItem(k,v)}catch{}},
 del(k){try{localStorage.removeItem(k)}catch{}}
};
const DEFAULTS={base:'https://api.deepseek.com',model:'deepseek-flash'};
const config=()=>({
 key:store.get('tutor-key')||'',
 base:(store.get('tutor-base')||DEFAULTS.base).replace(/\/+$/,''),
 model:store.get('tutor-model')||DEFAULTS.model
});
const chatKey='tutor-chat-'+data.id;
let history=[];
try{history=JSON.parse(store.get(chatKey)||'[]')}catch{}
let busy=false,controller=null;

// 把模型的回复变成页面元素。只认代码块、行内代码和加粗，其余一律当普通文字，不解析 HTML。
function inline(text,parent){
 for(const part of text.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/)){
  if(!part)continue;
  if(part.startsWith('**')&&part.endsWith('**')&&part.length>4){const b=document.createElement('strong');b.textContent=part.slice(2,-2);parent.append(b)}
  else if(part.startsWith('`')&&part.endsWith('`')&&part.length>2){const c=document.createElement('code');c.textContent=part.slice(1,-1);parent.append(c)}
  else parent.append(part);
 }
}
function format(text){
 const out=document.createDocumentFragment();
 text.split(/```[^\n]*\n?/).forEach((chunk,i)=>{
  if(i%2){const pre=document.createElement('pre');pre.textContent=chunk.replace(/\n$/,'');out.append(pre);return}
  for(const block of chunk.split(/\n{2,}/)){
   if(!block.trim())continue;
   const p=document.createElement('p');
   block.trim().split('\n').forEach((line,j)=>{if(j)p.append(document.createElement('br'));inline(line,p)});
   out.append(p);
  }
 });
 return out;
}
function bubble(message){
 const div=document.createElement('div');
 div.className='msg '+(message.role==='user'?'me':'tutor');
 const who=document.createElement('small');
 who.textContent=message.role==='user'?'你':'陪练';
 const body=document.createElement('div');
 body.append(message.content?format(message.content):'……');
 div.append(who,body);
 return div;
}
function render(){
 const visible=history.filter(m=>!m.hidden);
 $('log').replaceChildren(...visible.map(bubble));
 const started=history.length>0;
 $('start').hidden=started;
 $('talk').hidden=!started;
 $('reset').hidden=!started;
 $('send').hidden=busy;
 $('stop').hidden=!busy;
 $('input').disabled=busy;
 for(const chip of box.querySelectorAll('.chips button'))chip.disabled=busy;
}
function updateLast(){
 const last=$('log').lastElementChild,message=history[history.length-1];
 if(last&&message)last.replaceWith(bubble(message));
 const log=$('log');
 if(log.lastElementChild)log.lastElementChild.scrollIntoView({block:'nearest'});
}
function fail(text){$('error').textContent=text;$('error').hidden=!text}
function explain(status,detail){
 if(status===401)return '密钥无效。请在“模型设置”里检查后重新保存。';
 if(status===402)return '账户余额不足，请到模型服务的后台充值。';
 if(status===429)return '请求太频繁，稍等一会儿再发。';
 return '模型服务返回错误 '+status+'。'+detail.slice(0,160);
}
function fillSetup(){
 const c=config();
 $('key').value=c.key;$('base').value=c.base;$('model').value=c.model;
 $('keystate').textContent=c.key?'已保存密钥':'还没有填密钥';
}

async function send(text,hidden){
 if(busy||!text.trim())return;
 const c=config();
 if(!c.key){$('setup').open=true;fail('先在“模型设置”里填一次密钥。');$('key').focus();return}
 fail('');
 history.push({role:'user',content:text.trim(),hidden:!!hidden});
 const reply={role:'assistant',content:''};
 const messages=[{role:'system',content:data.system},...history.map(({role,content})=>({role,content}))];
 history.push(reply);
 busy=true;render();
 const body={model:c.model,messages,stream:true,temperature:0.4,max_tokens:1000};
 // DeepSeek 默认开着思考模式，回复慢而且温度不生效，这里关掉。
 if(c.base.includes('deepseek'))body.thinking={type:'disabled'};
 controller=new AbortController();
 let stopped=false;
 try{
  const response=await fetch(c.base+'/chat/completions',{
   method:'POST',signal:controller.signal,
   headers:{'Content-Type':'application/json',Authorization:'Bearer '+c.key},
   body:JSON.stringify(body)
  });
  if(!response.ok)throw new Error(explain(response.status,await response.text()));
  const reader=response.body.getReader(),decoder=new TextDecoder();
  let pending='';
  for(;;){
   const {done,value}=await reader.read();
   if(done)break;
   pending+=decoder.decode(value,{stream:true});
   const lines=pending.split('\n');
   pending=lines.pop();
   for(const line of lines){
    const payload=line.trim().replace(/^data:\s*/,'');
    if(!line.trim().startsWith('data:')||payload==='[DONE]')continue;
    let piece;
    try{piece=JSON.parse(payload).choices?.[0]?.delta?.content}catch{continue}
    if(piece){reply.content+=piece;updateLast()}
   }
  }
  if(!reply.content)throw new Error('模型没有返回内容，请再发一次。');
 }catch(error){
  stopped=error.name==='AbortError';
  if(!stopped||!reply.content){
   // 这一轮没有成功：撤掉这次的提问和空回复，把文字放回输入框。
   history.splice(-2,2);
   if(!hidden)$('input').value=text;
   if(!stopped)fail(error instanceof TypeError?'连不上模型服务。请检查网络和接口地址；有些服务不允许网页直接调用。':error.message);
  }
 }finally{
  busy=false;controller=null;
  store.set(chatKey,JSON.stringify(history));
  render();
  if(history.length)$('input').focus({preventScroll:true});
 }
}

for(const button of $('start').querySelectorAll('button'))button.onclick=()=>send(button.dataset.say,true);
for(const chip of box.querySelectorAll('.chips button'))chip.onclick=()=>send(chip.textContent);
function submit(){const text=$('input').value;if(!text.trim()||busy)return;$('input').value='';send(text)}
$('send').onclick=submit;
$('input').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();submit()}});
$('stop').onclick=()=>controller?.abort();
$('reset').onclick=()=>{
 if(busy)controller?.abort();
 history=[];store.del(chatKey);fail('');render();
};
$('save').onclick=()=>{
 const key=$('key').value.trim(),base=$('base').value.trim(),model=$('model').value.trim();
 if(key)store.set('tutor-key',key);else store.del('tutor-key');
 if(base&&base!==DEFAULTS.base)store.set('tutor-base',base);else store.del('tutor-base');
 if(model&&model!==DEFAULTS.model)store.set('tutor-model',model);else store.del('tutor-model');
 fillSetup();fail('');
 if(key)$('setup').open=false;
};
$('clear').onclick=()=>{store.del('tutor-key');fillSetup()};
fillSetup();
if(!config().key)$('setup').open=true;
render();
})();
