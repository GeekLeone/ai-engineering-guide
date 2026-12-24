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
 if(e.key==='/'&&!dialog.open&&!e.target.matches('input,textarea')){e.preventDefault();$('#search').click()}
});
if($('#filter')){
 const apply=()=>{
 const term=$('#filter').value.trim().toLowerCase();
 for(const item of all('.entry'))item.hidden=!item.textContent.toLowerCase().includes(term)||($('#available')?.checked&&item.dataset.ready!=='yes')||!!($('#kind')?.value&&item.dataset.kind!==$('#kind').value);
 for(const group of all('.unit'))group.hidden=!group.querySelector('.entry:not([hidden])');
 $('#empty').hidden=!!$('.entry:not([hidden])')
 };
 all('.filters input,.filters select').forEach(el=>el.oninput=apply);
 const id=new URLSearchParams(location.search).get('chapter');
 const entry=all('.entry').find(el=>el.querySelector('i')?.textContent===id);
 if(entry){entry.open=true;requestAnimationFrame(()=>entry.scrollIntoView())}
}
if($('article')){
 const article=$('article'),toc=$('#toc'),anchors=all('#toc a');
 if(innerWidth<=970)toc.open=false;
 const saved=Number(localStorageSafe());
 function localStorageSafe(){try{return localStorage.getItem('reading-size')}catch{return null}}
 if(saved>=15&&saved<=25)article.style.fontSize=saved+'px';
 for(const id of ['plus','minus'])$('#'+id).onclick=()=>{
 const size=Math.min(25,Math.max(15,parseFloat(getComputedStyle(article).fontSize)+(id==='plus'?1:-1)));
 article.style.fontSize=size+'px';try{localStorage.setItem('reading-size',size)}catch{}};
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
