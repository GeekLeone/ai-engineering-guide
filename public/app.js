(()=>{
const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
const dialog=$('dialog'),query=$('#query'),links=JSON.parse($('#links').textContent);
const menu=$('#menu');
function toggle(on){$('#global').classList.toggle('open',on);menu.setAttribute('aria-expanded',on)}
menu.onclick=()=>toggle(!$('#global').classList.contains('open'));
document.addEventListener('click',e=>{if(!menu.contains(e.target))toggle(false)});
function search(){
 const term=query.value.trim().toLowerCase();
 const results=links.filter(v=>(v[0]+v[2]).toLowerCase().includes(term));
 $('#results').replaceChildren(...results.map(([label,url,type])=>{
  const a=document.createElement('a'),tag=document.createElement('small');
  a.href=url;tag.textContent=type.split(' ')[0];a.append(tag,label);
  a.onclick=()=>dialog.close();return a;
 }));
 if(!results.length)$('#results').textContent='未找到结果，请换个关键词。';
}
$('#search').onclick=()=>{dialog.showModal();query.value='';search();query.focus()};
query.oninput=search;
dialog.addEventListener('click',e=>{if(e.target===dialog&&e.clientX<dialog.getBoundingClientRect().left)dialog.close()});
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&menu.getAttribute('aria-expanded')==='true'){toggle(false);menu.focus()}
 if(e.key==='/'&&!document.querySelector('dialog[open]')&&!e.target.matches('input,textarea')){e.preventDefault();$('#search').click()}
});
if($('#filter')){
 const apply=()=>{
 const term=$('#filter').value.trim().toLowerCase();
 const kind=$('.kinds .on')?.dataset.kind||'';
 for(const item of all('.entry'))item.hidden=!item.textContent.toLowerCase().includes(term)||!!(kind&&item.dataset.kind!==kind);
 const topic=$('.topics .on')?.dataset.group||'';
 for(const group of all('.unit'))group.hidden=!group.querySelector('.entry:not([hidden])')||!!(topic&&group.id!==topic);
 for(const b of all('.topics button[data-group]')){const g=b.dataset.group&&document.getElementById(b.dataset.group);if(g)b.querySelector('em').textContent=g.querySelectorAll('.entry:not([hidden])').length}
 $('#empty').hidden=!!$('.unit:not([hidden]) .entry:not([hidden])')
 };
 all('.filters input,.filters select').forEach(el=>el.oninput=apply);
 all('.kinds button').forEach(b=>b.onclick=()=>{all('.kinds button').forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',x===b)});apply()});
 all('.topics button').forEach(b=>b.onclick=()=>{all('.topics button').forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',x===b)});apply();const top=$('.pick').getBoundingClientRect().bottom;const first=$('.unit:not([hidden])');if(first&&(first.getBoundingClientRect().top<top||first.getBoundingClientRect().top>innerHeight*.7))scrollTo({top:scrollY+first.getBoundingClientRect().top-top-12})});
 const id=new URLSearchParams(location.search).get('chapter');
 const entry=all('.entry').find(el=>el.querySelector('i')?.textContent===id);
 if(entry){entry.open=true;requestAnimationFrame(()=>entry.scrollIntoView())}
}
if($('article')){
 const toc=$('#toc'),anchors=all('#toc a');
 if(innerWidth<=970)toc.open=false;
 function track(){let current=anchors.filter(a=>$(a.hash).getBoundingClientRect().top<135).pop();anchors.forEach(a=>a.classList.toggle('current',a===current))}
 anchors.forEach(a=>a.onclick=()=>{if(innerWidth<=970)toc.open=false;$(a.hash).focus({preventScroll:true})});
 addEventListener('scroll',track,{passive:true});track();
 for(const btn of all('.copy'))btn.onclick=async()=>{
 const code=btn.closest('.snippet').querySelector('code');
 try{await navigator.clipboard.writeText(code.textContent);btn.textContent='已复制'}
 catch{const range=document.createRange();range.selectNodeContents(code);const sel=getSelection();sel.removeAllRanges();sel.addRange(range);btn.textContent='已选中，请复制'}
 setTimeout(()=>btn.textContent='复制代码',2000)};
}
})();
