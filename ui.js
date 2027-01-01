'use strict';
const $=id=>document.getElementById(id);
const paths={
chat:'M5 4h14q2 0 2 2v10q0 2-2 2H10l-5 4v-4q-2 0-2-2V6q0-2 2-2M8 9h8M8 13h5',
send:'M4 12 20 4l-5 16-4-6-7-2zM11 14l9-10',
canvas:'M3 5q0-2 2-2h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2zM3 15l5-5 6 6 3-3 4 4M15 8a1.5 1.5 0 1 0 .1 0',
photos:'M6 4q0-2 2-2h12q2 0 2 2v12q0 2-2 2H8q-2 0-2-2zM2 7v13q0 2 2 2h13M6 14l5-5 5 5 3-3 3 3',
heart:'M12 21C-6 9 6-2 12 7C18-2 30 9 12 21Z',
box:'M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M8 4l9 5',
person:'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2q0-5 8-5t8 5v2',
people:'M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M2 21v-2q0-5 7-5t7 5v2M17 4q5 3 0 7M19 15q4 1 3 6',
gear:'M10 2h4l1 3 3 1 3 0 1 4-2 2 2 3-2 3-3 0-2 1-1 3h-4l-1-3-3-1-3 0-1-4 2-2-2-3 2-3h3l2-1zM15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
queue:'M4 6h1m4 0h12M4 12h1m4 0h12M4 18h1m4 0h12',right:'M9 5l7 7-7 7',
folder:'M2 6q0-2 2-2h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2zM2 10h20',
reset:'M4 11a8 8 0 1 1 2 7M4 5v6h6',minus:'M5 12h14',plus:'M5 12h14M12 5v14',x:'M6 6l12 12M18 6L6 18',
expand:'M8 3H3v5M16 3h5v5M3 16v5h5M16 21h5v-5',fit:'M3 9V4h5M16 4h5v5M3 15v5h5M16 20h5v-5M8 9h8v6H8z',
compare:'M12 2v20M8 5H3v14h5M16 5h5v14h-5',
wand:'M3 18L16 5l3 3L6 21zM12 9l3 3M6 3v5M3.5 5.5h5M19 15v6M16 18h6',
spark:'M10 4Q10 13 2 13Q10 13 10 22Q10 13 18 13Q10 13 10 4ZM18 2v7M14.5 5.5h7',
sliders:'M3 7h5m4 0h9M3 17h10m4 0h4M12 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
edit:'M14 5l5 5M3 21l5-1L21 7q2-2-4-5L4 15z',
shirt:'M7 3l-5 4 3 5 2-1v10h10V11l2 1 3-5-5-4q-5 6-10 0z',
face:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 10h.3M16 10h.3M8 15q4 4 8 0',
eye:'M2 12Q12-3 22 12Q12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
pose:'M9 3a2 2 0 1 0 4 0 2 2 0 1 0-4 0M3 9l8 1 8-4M11 10l2 5 6 4M13 15l-6 7',
sock:'M9 3h10v11L10 21Q2 24 3 16l6-4ZM9 7h10M15 16l-3-4',
brush:'M8 14L19 3q4-2 2 2L12 17M8 14q-5-1-5 7 8 1 9-4z',
info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 11v5m0-9h.1'
};
const icon=k=>'<i><svg viewBox="0 0 24 24"><path d="'+paths[k]+'"/></svg></i>';
document.querySelectorAll('[data-i]').forEach(el=>el.outerHTML=icon(el.dataset.i));
const esc=v=>String(v??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]));
const el=(tag,cls='',text='')=>{let e=document.createElement(tag);e.className=cls;e.textContent=text;return e};
function btn(parent,label,fn,cls='',symbol=''){let b=el('button',cls,label);if(symbol)b.insertAdjacentHTML('afterbegin',icon(symbol));b.onclick=fn;parent.append(b);return b}
const short=s=>s?.split(' · ').at(-1)||'';
let api,db,d,files=[],favs=[],current='',meta,stamp='',revision=-1,page='home',jobs={},serial=0,latest='',galleryLimit=32,editing=false;
let toastId,saveId,undo=null,dialogName='',ticks=0;
function toast(text){
 clearTimeout(toastId);
 const target=$('dialog').open?$('dialog'):document.body,notice=$('toast');
 if(notice.parentNode!==target)target.append(notice);
 notice.textContent=text;notice.hidden=false;toastId=setTimeout(()=>notice.hidden=true,4000)
}
window.addEventListener('unhandledrejection',e=>toast(e.reason?.message||'操作未完成，请重试'));
const call=(key,...args)=>api[key](...args);
const defaults=()=>({text:'',choices:{},count:1,multi:false,splits:[],cast:[['','','',''],['','','','']],interaction:'各自动作',
mode:db.fine?'精细插画':'快速预览',preset:'Anima 推荐',export:'原尺寸',regional:true,face:false,hand:false,enhance:false,
seed:'',pack:'',trigger:'',strength:.65,loras:[],rescaleCfg:true,cfgZeroStar:false,refMode:'角色',fidelity:'均衡',reference:'',focus:null,compiled:false});
function save(){clearTimeout(saveId);saveId=setTimeout(()=>call('save',d,++serial),180)}
function update(){delete d.negativeExtra;d.compiled=false;render();save()}
function modal(title,kind=''){$('inside').classList.remove('inspecting','fitLarge');dialogName=kind;$('dialogTitle').textContent=title;release($('inside'));if(!$('dialog').open)$('dialog').showModal();return $('inside')}
function closeModal(){if(downloading&&dialogName==='pack'){call('download_state',true)}$('dialog').close();dialogName=''}
$('dialog').addEventListener('cancel',()=>{if(downloading)call('download_state',true);dialogName=''});
$('dialog').onclick=e=>{if(e.target===$('dialog')){let r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)closeModal()}};
function ask(title,msg,action){let m=modal(title);m.append(el('p','',msg));let row=el('div','bar');m.append(row);btn(row,'取消',closeModal);btn(row,'确认',()=>{closeModal();action()},'primary')}
function resetForm(){ask('重置创作设置','清空本次描述、预设与参数，保留图库作品。',()=>{d=defaults();undo=null;update()})}
function clearChoices(){switchBoundPack(d.choices['角色']);d.choices={};update()}
function example(){undo=null;d.focus=null;d.text='sunlit garden after rain, dappled light through leaves, natural pose, gentle smile';d.multi=false;d.choices={'角色':'邦邦 · 丰川祥子','服装':'格纹背带裙'};d.loras=[];syncPackFields();d.reference='';update()}
async function tidy(){if(undo!==null){d.text=undo;undo=null}else{let v=await call('tidy',d.text,d.multi);if(d.text===v)return toast('没有重复行或可展开的标签，原文已保留');undo=d.text;d.text=v}update()}
$('input').oninput=()=>{delete d.negativeExtra;d.text=$('input').value;d.compiled=false;undo=null;writing();save()};
function writing(){visionLabel();$('dreamHint').textContent=L('只用下方描述和当前画质画一张，不套用手动预设。','One image using the brief and quality only.');$('askWriter').textContent=L('英文预览','English preview');$('dream').textContent=L('✦ 一句话画图','✦ Just draw');$('planScene').textContent=L('智能拆解','Plan');$('restoreScene').hidden=!directorUndo;$('length').textContent=d.text.length+' 字';$('tidy').innerHTML=icon('wand')+(undo!==null?'撤销整理':'整理提示词')}
function count(step){d.count=Math.min(8,Math.max(1,d.count+step));$('amount').textContent=d.count+' 张';save()}
const look={'角色':['person','#fce6ed','#cd5479'],'场景':['canvas','#def2eb','#388873'],'画风':['brush','#f0e7ff','#8764c1'],'服装':['shirt','#ffedd7','#b87535'],'动作':['pose','#e2ecff','#577ec3'],'表情':['face','#ffefce','#c88935'],'袜装':['sock','#e6edf9','#6280af'],'面部细节':['eye','#fce6f1','#b85f95']};
function chooseSelect(values,value,fn){let s=el('select');for(let v of values)s.add(new Option(v,v,false,value===v));s.onchange=()=>fn(s.value);return s}
function row(container,label,control){let r=el('label','formline',label);r.append(control);container.append(r);return control}
function selectField(parent,title,k,values){return row(parent,title,chooseSelect(values,d[k],v=>{d[k]=v;update()}))}
function render(){
 $('input').value=d.text;writing();count(0);
 let modes=$('mode');modes.replaceChildren();
 ['单人创作','多人合绘'].forEach((v,i)=>btn(modes,v,()=>{d.multi=!!i;update()},!!i===d.multi?'on':'',i?'people':'person'));
 let cast=$('cast');cast.replaceChildren();
 if(!d.multi&&d.choices['角色']){
  const tryOn=btn(cast,L('试衣间 · 对比搭配','Fitting room'),fittingRoom,'fittingEntry','shirt');
  tryOn.append(el('small','',short(d.choices['角色'])))
 }
 if(d.multi){
  let head=el('div','bar caption');cast.append(head);head.append(el('b','','人物站位'),el('div','grow'));
  if(d.cast.length<4)btn(head,'添加人物',()=>{d.splits=[];d.cast.push(['','','','']);update()},'','plus');
  btn(head,L('调整构图','Layout'),arrangeCast,'pill','sliders');
  drawLineup(cast);
  d.cast.forEach((r,i)=>{let b=el('div','bar castline');cast.append(b);
   btn(b,(i+1)+' · '+(short(r[0])||'选择角色'),()=>picker('角色',i,0),'pill','person');
   b.append(el('div','grow'));let selected=r.slice(1).filter(Boolean).map(short).join(' · ');let controls=btn(b,selected||'动作 / 服装',()=>personal(i),'pose','sliders');controls.title=selected||'动作 / 表情 / 服装';
   if(d.cast.length>2)btn(b,'',()=>{d.splits=[];d.cast.splice(i,1);update()},'','x')});
  if(d.cast.length!==2&&db.pairs.includes(d.interaction))d.interaction='各自动作';
  selectField(cast,'人物互动','interaction',db.interactions.concat(d.cast.length===2?db.pairs:[]))
 }
 let panel=$('choices');panel.replaceChildren();
 for(let key of Object.keys(look)){
  if(d.multi&&!['场景','画风'].includes(key))continue;
  let [sym,bg,fg]=look[key],v=d.choices[key],b=btn(panel,'',()=>picker(key),'preset'+(v?' has':''),sym);
  b.style.cssText='--bg:'+bg+';--fg:'+fg;
  b.insertAdjacentHTML('beforeend','<span>'+(v?'<small>'+key+'</small>'+esc(prefs.lang==='en'&&db.cards[key]?.[v]?db.cards[key][v].split('|')[0]:short(v)):key)+'</span>'+icon('right'))
 }
 let ex=$('extras');ex.replaceChildren();
 if(!d.multi)btn(ex,d.reference?'参考已选':'参考图',referenceDialog,'extra'+(d.reference?' has':''),'photos');
 const activeCount=(d.loras?.length||0)||(d.pack?1:0);
 btn(ex,activeCount?'增强 ×'+activeCount:'增强包',packDialog,'extra'+(activeCount?' has':''),'box');
 let quality=$('quality');quality.replaceChildren();
 ['快速预览','精细插画','高清细化'].forEach((v,i)=>btn(quality,v,()=>{d.mode=i?'精细插画':'快速预览';d.enhance=i===2;update()},(d.enhance?2:d.mode==='精细插画'?1:0)===i?'on':''));
 const fine=d.mode==='精细插画';
 const dimensions=fine?{portrait:[960,1440],landscape:[1440,960],square:[1152,1152],wide:[1536,864],tall:[864,1536]}:{portrait:[768,1152],landscape:[1152,768],square:[960,960],wide:[1280,720],tall:[720,1280]};
 const size=dimensions[d.aspect]||dimensions[d.multi?'landscape':'portrait'];
 $('resolution').textContent=d.export==='原尺寸'?size.map(n=>d.enhance&&(!d.reference||d.multi)?Math.round(n/12)*16:n).join(' × '):d.export;
 $('currentOpts').textContent=[d.face?'脸部':'',d.hand?'手部':'',d.seed?'固定种子':'随机种子'].filter(Boolean).join(' · ')
}
function personal(i){
 let m=modal('人物 '+(i+1)+'  ·  '+(short(d.cast[i][0])||'站位设置'));
 ['角色','动作','表情','服装'].forEach((key,k)=>{let b=btn(m,d.cast[i][k]||'选择'+key,()=>picker(key,i,k),'','right');row(m,key,b)});
 m.append(el('p','','人物按从左到右排列。选择互动时，互动姿势优先。'))
}
let examples={},exampleRequest=0,showLocalCards=true;
async function refreshCards(){
 const id=++exampleRequest,results=await call('examples');
 if(id===exampleRequest){examples=results;if($('dialog').open)$('results')?.onGalleryChange?.()}
}
function picker(key,i=-1,k=0){
 if(key==='角色'&&d.multi&&i===-1){i=d.cast.findIndex(r=>!r[0]);if(i<0)i=0}
 let m=modal('选择'+key),input=el('input');input.type='search';input.placeholder=key==='角色'?L('角色名、别名、作品或英文标签','Name, alias, series or tag'):'搜索中文、作品或英文关键词';m.append(input);
 let tools=el('div','bar pickerTools');m.append(tools);
 const cards=key==='角色'?{}:db.cards[key];
 let values=db.catalog[key],keys=Object.keys(values),active=i>=0?d.cast[i][k]:d.choices[key];
 function choose(v){
  if(i>=0){d.cast[i][k]=v}
  else{d.choices[key]=v;if(key==='角色'){
    switchBoundPack(active,v);
  }}
  closeModal();update();if(i>=0&&k)personal(i)
 }
 let favoritesOnly=false,mine=false,own=db.custom[key]||{},styleGroup='all';
 if(key!=='角色'){
  btn(tools,'新增'+key,()=>editCard(),'primary','plus');
  let filter=btn(tools,'我的预设 · '+Object.keys(own).length,()=>{mine=!mine;filter.classList.toggle('on',mine);draw()},'pill');
 }
 if(key==='画风'){
  for(const [id,label] of [['all','全部画风'],['artist','轻画风 · @画师'],['classic','经典画风']]){
   const gb=btn(tools,label,()=>{styleGroup=id;tools.querySelectorAll('.styleFilterBtn').forEach(x=>x.classList.toggle('on',x.dataset.sg===id));draw()},'pill styleFilterBtn'+(id==='all'?' on':''));
   gb.dataset.sg=id;
  }
 }
 function editCard(old=''){
  let box=modal((old?'编辑':'新增')+key),name=row(box,'名称',el('input'));
  name.maxLength=32;name.value=old||input.value.trim().slice(0,32);name.placeholder='给这张卡片起个名字';
  let words=el('textarea','cardWords');words.maxLength=800;words.value=old?values[old]:'';
  words.placeholder='例如 '+({动作:'waving with one hand, walking forward',场景:'a quiet bookstore on a rainy evening',服装:'cream cardigan, pleated skirt',袜装:'white ankle socks',表情:'gentle smile',面部细节:'light freckles',画风:'soft watercolor, delicate linework'}[key]);
  let note=el('p','','建议用英文短语。已安装本地翻译时也可输入中文，保存后会转为英文。');
  let bar=el('div','bar');box.append(words,note,bar);
  let pending=false;
  async function commit(remove){
   if(pending)return;
   const next=name.value.trim(),desc=words.value.trim();
   if(!remove&&(!next||!desc)){note.textContent='请填写名称和描述。';return}
   pending=true;note.textContent='正在保存…';
   try{
    const r=await call('change_preset',key,old,next,desc,remove);
    if(r.error){note.textContent=r.error;return}
    db.custom=r.custom;db.covers=r.covers;db.catalog[key]=r.values;refreshCards();
    if(old){
     const n=['角色','动作','表情','服装'].indexOf(key);
     if(d.choices[key]===old)d.choices[key]=remove?'':next;
     if(n>0)for(let person of d.cast)if(person[n]===old)person[n]=remove?'':next;
    }
    if(remove){update();picker(key,i,k)}else choose(next)
   }catch(e){note.textContent=String(e)}finally{pending=false}
  }
  if(old){let del=btn(bar,'删除',()=>{del.textContent='确认删除';del.onclick=()=>commit(true)},'quiet')}
  bar.append(el('div','grow'));btn(bar,'返回',()=>{if(!pending)picker(key,i,k)},'quiet');
  btn(bar,'保存并使用',()=>commit(false),'primary');name.focus()
 }
 let series='全部作品';
 if(key==='角色')tools.append(chooseSelect([series,...new Set(keys.map(v=>v.split(' · ')[0]))],series,v=>{series=v;draw()}));
 if(key==='角色'){
  const batch=btn(tools,L('补齐头像','Fill portraits'),fillPortraits,'quiet');batch.hidden=true;
  const stars=btn(tools,L('常用','Starred'),()=>{favoritesOnly=!favoritesOnly;batch.hidden=!favoritesOnly;stars.classList.toggle('on',favoritesOnly);draw()},'pill')
 }
 if(key==='角色')btn(tools,'自定义角色',newPerson,'quiet','plus');tools.append(el('div','grow'));btn(tools,'不使用',()=>choose(''),'quiet','x');
 let local;
 if(cards){
  if(key!=='场景'){
   const real=btn(tools,L('只看实图','With art'),()=>{onlyArt=!onlyArt;real.classList.toggle('on',onlyArt);draw()},'pill')
  }
  let toggle=btn(tools,L('列表','List'),()=>{list=!list;toggle.textContent=list?L('图卡','Cards'):L('列表','List');draw()},'pill');
  local=btn(tools,showLocalCards?L('隐藏作品','Hide results'):L('显示作品','Show results'),()=>{showLocalCards=showLocal=!showLocal;local.textContent=showLocal?L('隐藏作品','Hide results'):L('显示作品','Show results');draw()},'quiet');
  m.append(el('small','cardNote',L('点击选用 · 右上角放大 · Anima 为生成样图 · ♥ 本机作品','Click to select · Expand to inspect · Anima sample · ♥ local')))
 }
 let list=false,onlyArt=false,showLocal=showLocalCards;
 function coverFor(v){
  const slot=key+'/'+v;
  return [db.covers[slot],examples[slot]].find(name=>name&&files.some(f=>f[1]===name))
 }
 function inspect(v,opener){
  const scroll=result.scrollTop,slot=key+'/'+v;
  const details=el('section','cardDetails');
  m.append(details);m.classList.add('inspecting');
  function back(){
   release(details);details.remove();m.classList.remove('inspecting');
   result.scrollTop=scroll;(opener.isConnected?opener:input).focus({preventScroll:true})
  }
  details.onkeydown=e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();back()}};
  const head=el('div','bar');details.append(head);
  const ret=btn(head,L('返回','Back'),back,'quiet');
  const pageStep=dir=>{
   const options=Array.from(result.querySelectorAll('.inspectCard')),index=options.findIndex(x=>x.dataset.key===v);
   if(index===-1||options.length<2)return;
   const next=options[(index+dir+options.length)%options.length];
   back();inspect(next.dataset.key,next)
  };
  head.append(el('div','grow'));
  btn(head,'←',()=>pageStep(-1),'pill').title=L('上一张','Previous');
  btn(head,'→',()=>pageStep(1),'pill').title=L('下一张','Next');
  details.addEventListener('keydown',event=>{
   if(event.target.tagName==='INPUT')return;
   if(['ArrowLeft','ArrowRight'].includes(event.key)){event.preventDefault();event.stopPropagation();pageStep(event.key==='ArrowLeft'?-1:1)}
  });
  btn(head,L('选用这张卡','Use preset'),()=>choose(v),'primary');
  const body=el('div','cardBody'),art=el('div','cardArt'),side=el('div','cardSide');
  details.append(body);body.append(art,side);
  const recipe=cards[v],label=recipe?.split('|')[0];
  side.append(el('h2','',label?L(short(v),label):short(v)),el('p','cardPrompt',key==='角色'?[values[v],db.profiles[values[v]]].filter(Boolean).join(' · '):values[v]));
  const controls=el('div','bar'),status=el('small');side.append(controls,status);
  if(key!=='场景'){
   const make=btn(side,L('生成一张样图 · 存入图库','Render sample to gallery'),()=>previewOne(key,v,make,status),'pill','spark')
  }
  let saving=false;
  async function pin(name){
   if(saving)return;
   saving=true;
   try{
    db.covers=await call('pin_card',key,v,name);
    if(!details.isConnected)return;
    showLocalCards=showLocal=true;local.textContent=L('隐藏作品','Hide results');
    draw();opener=Array.from(result.querySelectorAll('.inspectCard')).find(b=>b.dataset.key===v)||input;
    show();status.textContent=name?L('封面已保存到本机','Cover saved locally'):L('已恢复自动匹配','Automatic matching restored')
   }catch{status.textContent=L('保存失败，请检查作品是否还在图库中。','Could not save. Check the gallery.')}
   finally{saving=false}
  }
  function show(){
   release(art);release(controls);
   let photo=showLocal&&coverFor(v);
   const bundled=db.samples.includes(slot);
   if(photo)thumb(art,photo,960);
   else if(bundled)sampleImage(art,slot);
   else if(recipe)art.append(sketch(key,recipe));
   else art.append(el('p','',L('可以从图库选一张封面','Choose a gallery cover')));
   if((photo||bundled)&&recipe)btn(controls,L('对照示意图','Compare sketch'),()=>{
    if(art.querySelector('img')){release(art);art.append(sketch(key,recipe))}
    else{release(art);if(photo)thumb(art,photo,960);else sampleImage(art,slot)}
   },'pill');
   if(photo&&bundled)btn(controls,L('内置样图','Built-in sample'),()=>{release(art);sampleImage(art,slot)},'pill');
   if(db.covers[slot])btn(controls,L('恢复自动','Restore auto'),()=>pin(''),'quiet')
  }
  show();
  const bar=el('div','bar');side.append(bar);
  bar.append(el('b','',L('从图库选封面','Choose cover')),el('div','grow'));
  let starred=false;
  const filter=btn(bar,L('只看收藏','Favorites'),()=>{starred=!starred;filter.classList.toggle('on',starred);galleryCards()},'pill');
  const search=el('input'),tiles=el('div','coverTiles');search.type='search';search.placeholder=L('搜索文件名','Filter by filename');
  side.append(search,tiles);
  function galleryCards(){
   release(tiles);
   let items=files.map(f=>f[1]).filter(n=>(!starred||favs.includes(n))&&n.toLowerCase().includes(search.value.toLowerCase().trim()));
   if(!items.length)tiles.append(el('small','',L('暂无匹配作品','No matching images')));
   function more(){
    for(let name of items.splice(0,32)){
     let b=btn(tiles,'',()=>pin(name));b.title=name;b.setAttribute('aria-label',name);thumb(b,name,192)
    }
    if(items.length){let next=btn(tiles,L('更多','More'),()=>{next.remove();more()})}
   }
   more()
  }
  details.onGalleryChange=()=>{show();if(showLocal)galleryCards()};
  search.oninput=galleryCards;
  if(showLocal)galleryCards();
  else btn(tiles,L('查看图库','Show gallery'),galleryCards,'pill');
  ret.focus()
 }
 let result=el('div');result.id='results';result.style.marginTop='12px';m.append(result);
 function draw(){
  release(result);result.classList.toggle('visualGrid',!!cards&&!list);result.dataset.group=key;let q=input.value.trim().toLowerCase();
  for(let v of keys){
   let personalCard=Object.hasOwn(own,v);if(mine&&!personalCard)continue;
   if(key==='画风'&&styleGroup!=='all'){
    const isLight=v.startsWith('轻画风')||v.startsWith('轻增强')||/@[a-z0-9_]+/i.test(values[v]);
    if(styleGroup==='artist'&&!isLight)continue;
    if(styleGroup==='classic'&&isLight)continue;
   }
   if(favoritesOnly&&!prefs.roles?.includes(v))continue;
   if(series!=='全部作品'&&!v.startsWith(series+' · '))continue;
   if(onlyArt&&!db.samples.includes(key+'/'+v)&&!(showLocal&&coverFor(v)))continue;
   const recipe=cards?.[v],label=recipe?.split('|')[0];
   const indexed=[v,label,values[v],...(key==='角色'?(db.aliases[values[v]]||[]):[])].join(' ');
   if(!searchKey(indexed).includes(searchKey(q)))continue;
   let parent=result;if(personalCard){parent=el('div','ownCard');result.append(parent)}
   let wrap=parent;
   if(cards){wrap=el('div','cardWrap');parent.append(wrap)}
   let b=btn(wrap,'',()=>choose(v),'option'+(v===active?' on':''));
   if(key==='角色'&&!list){
    const star=btn(wrap,prefs.roles?.includes(v)?'★':'☆',async()=>{
     star.disabled=true;
     try{prefs.roles=await call('star_role',v);star.textContent=prefs.roles.includes(v)?'★':'☆';if(favoritesOnly)draw()}
     finally{star.disabled=false}
    },'starRole');
    star.title=L('加入或移出常用角色','Toggle starred character')
   }
   let cover=coverFor(v);
   if(!list&&showLocal&&cover&&files.some(x=>x[1]===cover)){thumb(b,cover,320);if(cards)b.append(el('em','localMark','♥'))}
   else if(!list&&db.samples.includes(key+'/'+v)){sampleImage(b,key+'/'+v);b.append(el('em','sampleTag','Anima'))}
   else if(!list&&recipe)b.append(sketch(key,recipe));
   else if(key==='画风'&&!list){
    const swatch=el('div','styleSwatch');
    const hue=(Array.from(v).reduce((s,c)=>s+c.charCodeAt(0),0)*37)%360;
    swatch.style.background='linear-gradient(135deg,hsl('+hue+' 78% 92%),hsl('+((hue+58)%360)+' 74% 86%))';
    const tagMatch=values[v].match(/@[a-z0-9_()]+/i);
    swatch.append(el('span','',tagMatch?tagMatch[0]:(v.startsWith('轻增强')?'✦ 精修':'画风')));
    b.append(swatch);
   }
   else if(key==='角色'){let avatar=el('div','avatar',short(v).slice(0,1));avatar.style.setProperty('--tone',v.charCodeAt(v.length-1)%360);b.append(avatar)}
   b.append(el('span','',label?L(short(v),label):short(v)),el('small','',key==='角色'?v.split(' · ')[0]+' · '+values[v]:values[v]));
   if(personalCard)btn(parent,'我的 · 编辑',()=>editCard(v),'quiet');
   if(cards){
    const zoom=btn(wrap,'',()=>inspect(v,zoom),'inspectCard','expand');
    zoom.dataset.key=v;zoom.title=L('放大预览与更换封面','Preview & change cover');
    zoom.setAttribute('aria-label',zoom.title+' '+short(v))
   }
   b.title=values[v]
  }
  if(!result.childElementCount)result.append(el('small','emptyCards',favoritesOnly?L('点角色头像上的星星，将角色加入常用。','Star a character to see them here.'):'没有匹配的预设'))
 }
 result.onGalleryChange=()=>{
  const y=result.scrollTop;draw();result.scrollTop=y;
  m.querySelector('.cardDetails')?.onGalleryChange?.()
 };
 input.oninput=draw;draw();input.focus()
}
function advanced(){
 let m=modal('高级设置');
 const ratios={'':L('自动','Auto'),portrait:'2:3',landscape:'3:2',square:'1:1',wide:'16:9',tall:'9:16'};
 row(m,L('画幅','Aspect ratio'),chooseSelect(Object.values(ratios),ratios[d.aspect||''],label=>{d.aspect=Object.keys(ratios).find(k=>ratios[k]===label);update()}));
 selectField(m,'导出尺寸','export',['原尺寸','长边 2K','长边 4K']);
 selectField(m,'质量词方案','preset',['Anima 推荐','我的原有预设']);
 const cfgBoxes={};
 for(let [k,l] of [['face','面部细化'],['hand','手部修复 · 实验'],['regional','多人分区引导'],['rescaleCfg','RescaleCFG 线条优化（精细模式）'],['cfgZeroStar','语义精准引导（CFG-Zero*）']]){
  let c=el('input');c.type='checkbox';c.checked=d[k]!==false&&!!d[k];
  if(k==='rescaleCfg'||k==='cfgZeroStar')cfgBoxes[k]=c;
  c.onchange=()=>{
   d[k]=c.checked;
   if(k==='rescaleCfg'&&c.checked&&cfgBoxes.cfgZeroStar){d.cfgZeroStar=false;cfgBoxes.cfgZeroStar.checked=false}
   if(k==='cfgZeroStar'&&c.checked&&cfgBoxes.rescaleCfg){d.rescaleCfg=false;cfgBoxes.rescaleCfg.checked=false}
   update()
  };
  row(m,l,c)
 }
 let seed=el('input');seed.value=d.seed;seed.placeholder='留空随机';seed.oninput=()=>{d.seed=seed.value.trim();save()};row(m,'随机种子',seed);
 if(meta?.seed)btn(m,'用画布作品的种子',()=>{d.seed=meta.seed;seed.value=d.seed;update()},'pill');
 m.append(el('p','','细化会额外占用显存。2K / 4K 导出采用等比缩放。'));btn(m,'完成',()=>{closeModal();render()},'primary')
}
function canUsePack(name){
 return db.packs.includes(name)&&db.packMeta?.[name]?.compatible!==false
}
function switchBoundPack(previous,next){
 const roles=db.catalog['角色'],old=db.bindings[roles[previous]],bind=db.bindings[roles[next]];
 if(old)d.loras=d.loras.filter(x=>x.name!==old.lora);
 if(bind&&!d.reference&&canUsePack(bind.lora)&&!d.loras.some(x=>x.name===bind.lora)){
  if(d.loras.length>=3)toast(L('已选满 3 层，未添加角色增强包','All 3 slots in use. Character add-on skipped.'));
  else d.loras.unshift({name:bind.lora,strength:bind.strength,trigger:bind.trigger||'',kind:'角色'})
 }
 syncPackFields()
}
function loadPackSettings(){
 if(d.reference)d.loras=[];
 else if(!Array.isArray(d.loras)||!d.loras.length){
  const info=db.packMeta?.[d.pack]||{};
  d.loras=d.pack?[{name:d.pack,strength:d.strength,trigger:d.trigger??info.keyword??'',kind:info.category||''}]:[]
 }
 const count=d.loras.length;
 d.loras=d.loras.filter(x=>x?.name&&canUsePack(x.name));
 syncPackFields();
 return d.loras.length===count
}
function syncPackFields(){
 d.loras=(d.loras||[]).slice(0,3);
 if(d.loras.length){d.pack=d.loras[0].name;d.strength=d.loras[0].strength;d.trigger=d.loras[0].trigger||''}
 else{d.pack='';d.trigger=''}
}
function packDialog(){
 loadPackSettings();
 let m=modal('增强包 / LoRA（最多叠加 3 层）');
 let top=el('div','bar packActions');m.append(top);
 btn(top,'在线搜索（国内直连）',()=>openPacks(),'primary','box');
 btn(top,'导入文件（可多选）',async()=>{let r=await call('tool','packs','');if(r.packs?.length){db=await call('init');for(const n of r.packs)if(canUsePack(n)&&d.loras.length<3&&!d.loras.some(x=>x.name===n)){d.reference='';d.focus=null;const info=db.packMeta?.[n]||{};d.loras.push({name:n,strength:info.strength||.65,trigger:info.keyword||'',kind:info.category||''})}syncPackFields();update();packDialog()}},'','folder');
 btn(top,'导入文件夹',async()=>{let r=await call('tool','packs_folder','');if(r.packs?.length){db=await call('init');toast('已导入 '+r.packs.length+' 个 Anima 增强包');packDialog()}},'quiet','folder');
 btn(top,'打开目录',()=>call('lora_folder'),'quiet','folder');
 const warning=el('div','loraWarn');m.append(warning);
 function updateStrength(){
  const total=d.loras.reduce((s,x)=>s+Number(x.strength||0),0);
  warning.hidden=total<=1.5;
  warning.textContent=L('当前总强度为 '+total.toFixed(2)+'，建议降至 1.50 以内。','Total strength '+total.toFixed(2)+'. Try 1.50 or less.')
 }
 updateStrength();
 d.loras.forEach((item,idx)=>{
  let box=el('div','loraSlot');m.append(box);
  let head=el('div','bar');box.append(head);
  const info=db.packMeta?.[item.name]||{};
  head.append(el('b','',(idx+1)+' · '+(info.title||item.name)),el('div','grow'));
  if(info.needs_clip)head.append(el('em','clipBadge','CLIP'));
  if(info.category)head.append(el('small','',info.category));
  btn(head,'',()=>{d.loras.splice(idx,1);syncPackFields();update();packDialog()},'','x');
  let scale=el('input');scale.type='range';scale.min=0;scale.max=1.5;scale.step=.05;scale.value=item.strength;
  let r=el('div','formline');let amount=el('b','',Number(item.strength).toFixed(2));r.append(el('span','','影响强度'),scale,amount);box.append(r);
  scale.oninput=()=>{item.strength=Number(scale.value);amount.textContent=item.strength.toFixed(2);syncPackFields();updateStrength();save()};
  let trig=el('input');trig.placeholder='触发词（没有可留空）';trig.value=item.trigger||'';trig.oninput=()=>{item.trigger=trig.value;syncPackFields();save()};row(box,'触发词',trig);
  const sugg=info.suggested_triggers||[];
  if(sugg.length){let tr=el('div','triggerRow');box.append(tr);for(let w of sugg.slice(0,6))btn(tr,w,()=>{item.trigger=w;trig.value=w;syncPackFields();save()})}
 });
 if(d.loras.length<3){
  const avail=db.packs.filter(n=>canUsePack(n)&&!d.loras.some(x=>x.name===n));
  row(m,d.loras.length?'叠加本机增强包':'本机增强包',chooseSelect(['关闭',...avail],'关闭',v=>{
   if(v==='关闭')return;
   const info=db.packMeta?.[v]||{};
   d.reference='';d.focus=null;
   d.loras.push({name:v,strength:info.strength||.65,trigger:info.keyword||db.keywords[v]?.keyword||(/backgwa/i.test(v)?'backgwa':''),kind:info.category||''});
   syncPackFields();update();packDialog()
  }));
 }
 if(!d.multi&&d.choices['角色'])btn(m,d.pack?'记住此角色的主增强包':'解除该角色的绑定',async()=>{db.bindings=await call('bind_pack',d.choices['角色'],d.pack,d.strength,d.trigger);closeModal();toast(d.pack?'已保存角色增强设置':'已解除角色绑定')},'pill');
 m.append(el('p','','推荐叠加顺序：质感增强 (0.30) + 画风 (0.50) + 角色 (0.65)。增强包不可与参考图同时使用。'));btn(m,'完成',closeModal,'primary')
}
async function setRef(name=''){
 let path=await call('reference',name);if(!path)return;
 d.reference=path;d.focus=null;d.loras=[];syncPackFields();d.multi=false;update();referenceDialog()
}
async function referenceDialog(){
 let m=modal('参考图');btn(m,'选择本地图片',()=>setRef(),'primary','photos');if(current)btn(m,'使用画布作品',()=>setRef(current));
 if(d.reference){
  const img=el('img');img.style='max-height:150px;display:block;margin:14px 0;border-radius:10px';m.append(img);
  call('ref_image',d.reference).then(src=>{if(src)img.src=src});
  m.append(el('small','',d.reference.split(/[\\/]/).at(-1)));
  selectField(m,'参考对象','refMode',['角色','角色和画风','仅画风']);selectField(m,'相似度','fidelity',['自由发挥','均衡','紧跟参考']);
  btn(m,d.focus?'重新框选':'框选人物',async()=>{let r=await call('tool','crop',d.reference);if('focus'in r){d.focus=r.focus;update();referenceDialog()}},'pill');
  btn(m,'移除参考图',()=>{d.reference='';d.focus=null;update();closeModal()},'quiet','x')
 }
 m.append(el('p','','选择参考图会切换至单人创作，并关闭增强包。'));btn(m,'完成',closeModal,'primary')
}
let scaleFactor=1,panX=0,panY=0,fitted=true,drag=null,before='',generation=0;
const viewport=$('viewport'),art=$('art'),stage=$('stage');
let tools=el('div');tools.id='tools';stage.append(tools);
function tool(label,fn,sym,show=false){let b=btn(tools,'',fn,'',sym);b.title=label;if(show)b.append(el('span','toolLabel',label));return b}
let heart=tool('收藏',()=>favorite(current),'heart');tool('复用',restore,'reset',true);tool('重绘',retouch,'edit',true);tool('作品信息',details,'info');tool('移到回收站',discard,'trash');
function place(){
 if(!meta?.size?.length)return;
 let [w,h]=meta.size;
 if(fitted)scaleFactor=Math.min(viewport.clientWidth/w,viewport.clientHeight/h);
 let W=w*scaleFactor,H=h*scaleFactor;
 panX=Math.max(-W*.48,Math.min(W*.48,panX));panY=Math.max(-H*.48,Math.min(H*.48,panY));
 art.style.width=W+'px';art.style.height=H+'px';art.style.left=(viewport.clientWidth-W)/2+panX+'px';art.style.top=(viewport.clientHeight-H)/2+panY+'px';
 $('ratio').textContent=Math.round(scaleFactor*100)+'%'
}
function fit(){fitted=true;panX=panY=0;place()}
function scale(v,absolute=false){if(!current)return;fitted=false;scaleFactor=Math.max(.04,Math.min(5,absolute?v:scaleFactor*v));if(absolute)panX=panY=0;place()}
function wide(){document.body.classList.toggle('wide');fit()}
new ResizeObserver(place).observe(viewport);
art.onwheel=e=>{e.preventDefault();scale(e.deltaY<0?1.12:1/1.12)};
art.ondblclick=()=>fitted?scale(1,true):fit();
function split(p){p=Math.max(0,Math.min(100,p));$('before').style.clipPath='inset(0 '+(100-p)+'% 0 0)';$('divider').style.left=p+'%'}
art.onpointerdown=e=>{art.setPointerCapture(e.pointerId);drag=[e.clientX-panX,e.clientY-panY];art.onpointermove(e)};
art.onpointermove=e=>{if(!drag)return;if(before)split((e.clientX-art.getBoundingClientRect().left)*100/art.offsetWidth);else{panX=e.clientX-drag[0];panY=e.clientY-drag[1];place()}};
art.onlostpointercapture=()=>drag=null;
function endComparison(){before='';art.classList.remove('comparing');$('compareHint').hidden=true;$('compare').innerHTML=icon('compare')+'对比'}
async function startComparison(name){
 closeModal();let at=current;let src=await call('image',name,4096);if(at!==current)return;
 before=name;$('before').src=src;art.classList.add('comparing');split(50);$('compareHint').hidden=false;$('compare').innerHTML=icon('x')+'结束对比';fit()
}
function chooseCompare(){
 if(before)return endComparison();
 let m=modal('选择左侧对照作品');let original=meta?.recipe?.original;
 if(original&&files.some(p=>p[1]===original))btn(m,'对比原图',()=>startComparison(original),'primary');
 let r=el('div');r.id='results';m.append(r);
 for(let [,name] of files){if(name===current)continue;let b=btn(r,'',()=>startComparison(name),'option');thumb(b,name,260);b.append(el('small','',name))}
 if(!r.childElementCount)r.append(el('p','','暂无其他作品'))
}
async function selectArt(name){
 let ticket=++generation;current=name;stamp=files.find(x=>x[1]===name)?.[0];meta=null;endComparison();
 $('filename').textContent='';$('photo').removeAttribute('src');art.hidden=!name;$('blank').hidden=!!name;
 for(let id of ['tools','zoom','compare'])$(id).hidden=!name;
 for(let b of $('film').children)b.classList.toggle('selected',b.title===name);
 if(!name)return;
 let [info,url]=await Promise.all([call('info',name),call('image',name,4096)]);if(ticket!==generation)return;
 meta=info;if(!info.size.length)return toast('无法读取图片');
 $('photo').src=url;$('filename').textContent=name.replace(/^NekoCanvas_/,'').replace(/_?\.png$/,'')+'　/　'+info.size.join(' × ');
 $('filename').title=name;heart.classList.toggle('liked',favs.includes(name));fit()
}
let loading=0;const todo=[];
function drain(){while(loading<4&&todo.length){let {img,name,size}=todo.shift();if(!img.isConnected)continue;loading++;
 (img.dataset.sample?call('sample',img.dataset.sample):call('image',name,size)).then(src=>{if(img.isConnected)img.src=src}).catch(()=>{}).finally(()=>{loading--;drain()})}}
let observer=new IntersectionObserver(items=>{for(let item of items)if(item.isIntersecting){let img=item.target;observer.unobserve(img);todo.push({img,name:img.dataset.name,size:+img.dataset.size})}drain()},{rootMargin:'150px'});
function thumb(parent,name,size=180){let img=el('img');img.dataset.name=name;img.dataset.size=size;img.alt='';parent.append(img);observer.observe(img)}
function release(parent){parent.querySelectorAll('img').forEach(img=>observer.unobserve(img));parent.replaceChildren()}
function film(){
 let f=$('film');release(f);$('total').textContent=files.length+' 张';
 for(let [,name] of files.slice(0,30)){let b=btn(f,'',()=>selectArt(name),name===current?'selected':'');b.title=name;thumb(b,name)}
 if(!files.length)f.append(el('small','','新作品会保存在这里'))
}
$('film').onwheel=e=>{if(e.deltaY){$('film').scrollLeft+=e.deltaY;e.preventDefault()}};
async function favorite(name){
 favs=await call('favorites',name);heart.classList.toggle('liked',favs.includes(current));
 if(page!=='home')gallery();toast(favs.includes(name)?'已收藏':'已取消收藏')
}
function discard(){
 let target=current,time=stamp;
 ask('移到回收站？',target+'\n只移走这张作品，其他版本不会受到影响。',async()=>{await call('recycle',target,time);toast('已移到回收站');revision=-1})
}
async function pictureLab(engine='anima',name='',recipe=null){
 const m=modal(L('图片反推与绘画','Image to prompt & draw'),'lab'),root=el('div','pictureLab');
 m.append(root);
 const line=()=>{let row=el('div','labRow');root.append(row);return row};
 const drop=el('div','labDrop'),preview=el('img'),intro=el('div');
 preview.hidden=true;drop.append(preview,intro);root.append(drop);
 intro.append(el('b','',L('选择、拖入或粘贴图片','Pick, drop or paste a picture')),el('small','',L('仅在本机处理 · 优先读取原图参数','Local only · Reads embedded prompts first')));
 const choose=btn(drop,L('选图','Browse'),()=>select(''),'pill','photos');
 const modes=line(),status=el('small','labStatus'),words=el('textarea'),zh=el('p','labZh');
 words.placeholder=L('反推结果可在这里编辑，也可以直接输入一段画面描述。','Edit the recovered prompt here or describe a new picture.');
 words.value=recipe?.positive||recipe?.prompt||(engine==='moss'?(document.body.classList.contains('chatting')?$('wish').value:d.text):'');
 words.maxLength=4096;words.rows=5;zh.hidden=true;
 root.append(status,words,zh);
 const guidance=el('div','editAdvice'),guideText=el('small'),editInput=el('textarea');
 guidance.append(guideText);root.append(guidance,editInput);
 editInput.rows=3;editInput.maxLength=4096;
 editInput.placeholder=L('只写想改的地方，例如把和服改为深红色，保留脸和紫藤。','Describe the change only, e.g. Make the kimono dark red. Keep the face and flowers.');
 editInput.value=engine==='moss_edit'?words.value:'';
 if(engine==='moss_edit')words.value='';
 const edit=line(),change=el('input');change.maxLength=600;change.placeholder=L('接着改，例如把背景换成图书馆','Change the background to a library…');edit.append(change);
 const tweak=btn(edit,L('修改描述','Revise'),()=>revise(),'pill','wand');
 const tools=line();
 btn(tools,L('复制提示词','Copy prompt'),()=>copyText(words.value),'pill');
 btn(tools,L('填入对话','Use in chat'),()=>{
  if(!words.value.trim()||words.value.length>600)return toast(L('请将描述控制在 1–600 字','Use 1–600 characters'));
  const value=words.value;
  const fill=()=>{closeModal();if(!document.body.classList.contains('chatting'))$('simpleMode').click();newRoom();$('wish').value=value;roomActive.draft=value;$('wish').focus()};
  if($('wish').value.trim())ask(L('打开新对话？','Start a chat?'),L('当前未发送的输入将被替换。','Replace the current unsent message?'),fill);else fill()
 },'pill');
 const more=el('details');more.append(el('summary','',L('负向提示词与种子','Negative prompt and seed')));
 const neg=el('textarea'),seed=el('input');neg.rows=2;neg.placeholder=L('留空使用模型默认负向词','Blank for model defaults');seed.placeholder=L('随机种子','Random seed');seed.inputMode='numeric';seed.value=recipe?.seed??'';neg.value=recipe?.negative||'';more.append(neg,seed);root.append(more);
 const settings=line();
 function selectBox(title,items,value){
  const box=el('select');box.setAttribute('aria-label',title);
  for(const [id,label] of items)box.add(new Option(label,id));
  box.value=value;settings.append(box);return box
 }
 const model=selectBox('Model',[['anima','Anima'],['moss','MOSS-Image'],['moss_edit',L('MOSS 原图编辑','MOSS Image Edit')]],engine);
 const aspect=selectBox('Aspect',[['square','1:1'],['landscape','3:2'],['portrait','2:3'],['wide','16:9'],['tall','9:16']],recipe?.settings?.aspect||'square');
 const quality=selectBox('Quality',[['快速预览',L('快速预览','Preview')],['精细插画',L('精细插画','Fine')]],recipe?.settings?.mode||(engine==='anima'&&db.fine?'精细插画':'快速预览'));
 const note=el('small','labStatus');root.append(note);
 let path='',payload='',busy=false,ready=false,mode='auto',original='',timer,sourceName='',analysis=null;
 let editingSource=engine==='moss_edit';
 const params={edit:{},text:{}};
 function localSource(){
  if(!sourceName)return;
  for(const t of threads){
   const versions=t.turns.filter(r=>r.plan&&!r.error);
   const index=versions.findIndex(r=>r.image===sourceName);
   if(index>=0)return {t,index,plan:versions[index].plan}
  }
 }
 const local=btn(guidance,L('回到原对话局部修改','Edit locally in original chat'),()=>run(async()=>{
  const src=localSource();
  if(!src||src.t.busy||editing)throw Error(L('请等待任务结束后重试','Wait for the current job first'));
  const request=editInput.value.trim();
  const value='第'+(src.index+1)+'张，'+request;
  if(value.length>600)throw Error(L('请缩短修改指令','Shorten the instruction'));
  if(request){
   const check=await call('check_local',sourceName,src.plan,request);
   if(check.error)throw Error(check.error);
  }
  if(!active())return;
  const draft=src.t===roomActive?$('wish').value:src.t.draft;
  if(draft?.trim())throw Error(L('原对话有未发送的草稿，请先处理草稿。','Finish the existing draft first.'));
  closeModal();simple();switchThread(src.t);
  $('wish').value=src.t.draft=value;$('wish').focus()
 }),'pill');
 function showSource(){
  const isEdit=model.value==='moss_edit';
  guidance.hidden=editInput.hidden=!isEdit;
  edit.hidden=words.hidden=tools.hidden=isEdit;
  modes.hidden=isEdit||!(path||payload);
  zh.hidden=isEdit||!zh.textContent;
  local.hidden=!isEdit||!localSource();
  guideText.textContent=L('换装、换背景或改光影用 MOSS。只改一个人的动作或清理桌上的书，建议用原对话中的 Anima 局部重绘。', 'Use MOSS for outfits, backgrounds and lighting. For one pose or a book on a desk, use Anima in the original chat.')+
   (local.hidden?L(' 当前图片没有关联的对话。',' No linked conversation.') : L(' 返回后确认再发送。',' Review before sending.'));
  intro.querySelector('small').textContent=isEdit?L('只用原图和修改指令 · 另存新图','Edit from the image · Saves a new copy'):L('仅在本机处理 · 优先读取原图参数','Local only · Reads embedded prompts first')
 }
 const active=()=>root.isConnected&&dialogName==='lab'&&$('dialog').open;
 const draw=btn(settings,L('画一张','Draw'),()=>run(submit),'primary','spark');
 const install=btn(root,L('安装 MOSS · 约 13 GB','Install MOSS · 13 GB'),()=>run(async()=>{
  const id=setInterval(async()=>{const s=await call('moss_status');if(active())note.textContent='MOSS · '+s.progress+'%'},1500);
  try{const r=await call('install_moss');if(r.error)throw Error(r.error)}
  finally{clearInterval(id);await modelInfo()}
 }),'pill');
 const installEdit=btn(root,L('安装 MOSS 编辑包 · 284 MB','Install MOSS Edit · 284 MB'),()=>run(async()=>{
  const id=setInterval(async()=>{const s=await call('moss_status');if(active())note.textContent='MOSS Edit · '+s.progress+'%'},1500);
  try{const r=await call('install_moss_edit');if(r.error)throw Error(r.error)}
  finally{clearInterval(id);await modelInfo()}
 }),'pill');
 const vision=btn(root,L('安装本地视觉组件（最多约 2 GB）并继续','Install local vision (up to 2 GB) and continue'),()=>run(async()=>{
  status.textContent=L('正在安装视觉组件…','Installing local vision…');
  const r=await call('install_vision');if(r.error)throw Error(r.error);vision.hidden=true;
  if(mode==='revise')await rewrite();else await analyze(mode)
 }),'pill');
 vision.hidden=install.hidden=installEdit.hidden=true;
 async function modelInfo(){
  const isMoss=model.value==='moss',isEdit=model.value==='moss_edit';
  if(isEdit!==editingSource){
   params[editingSource?'edit':'text']={seed:seed.value,neg:neg.value,status:status.textContent};
   const values=params[isEdit?'edit':'text'];
   seed.value=values.seed||'';neg.value=values.neg||'';more.open=!!(neg.value||seed.value);
   status.textContent=values.status||'';vision.hidden=true;
   editingSource=isEdit
  }
  showSource();
  aspect.hidden=isEdit;
  ready=!(isMoss||isEdit);draw.hidden=isMoss||isEdit;install.hidden=true;installEdit.hidden=true;
  words.placeholder=isEdit?L('写下要改的内容，例如：只把浅蓝和服换成深红金色刺绣和服，保持人物和背景不变。','Describe only the change, e.g. Change only the dress to black. Keep face, pose and background unchanged.'):L('反推结果可在这里编辑，也可以直接输入一段画面描述。','Edit the recovered prompt here or describe a new picture.');
  draw.textContent=isEdit?L('编辑原图','Edit image'):L('画一张','Draw');
  note.textContent=L('按文字重新绘制，不会锁定原图。','Draws from text. The source image is not locked.');
  if(!isMoss&&!isEdit)return;
  const s=await call('moss_status');if(!active()||model.value!==(isEdit?'moss_edit':'moss'))return;
  if(isEdit){
   ready=!!s.editReady;draw.hidden=!ready;installEdit.hidden=ready;
   if(!s.ready)installEdit.textContent=L('安装 MOSS 与编辑包 · 约 13.3 GB','Install MOSS + edit · 13.3 GB');
   note.textContent=ready?L('MOSS 会重绘整张，细节可能变化。8 GB 显存建议先用快速预览。','MOSS repaints the frame. Details may change. Try Preview on 8 GB GPUs.'):L('需要 MOSS 底模和编辑增强包，支持断点续传。','Requires MOSS and its edit adapter. Resumable.');
  }else{
   ready=s.ready;draw.hidden=!ready;install.hidden=ready;
   note.textContent=ready?L('MOSS 文生图 · 8 GB 显存建议先用快速预览。','MOSS text to image · Try Preview on 8 GB GPUs.'):L('可选模型，需新版 ComfyUI 和约 13 GB 磁盘。支持断点续传。','Optional · Recent ComfyUI and 13 GB of disk space required. Resumable.');
  }
 }
 model.onchange=modelInfo;
 async function run(fn){
  if(busy||!active())return;
  busy=true;root.querySelectorAll('input,button,select,textarea').forEach(x=>x.disabled=true);
  try{await fn()}catch(e){status.textContent=e.message||String(e)}
  finally{clearInterval(timer);busy=false;root.querySelectorAll('input,button,select,textarea').forEach(x=>x.disabled=false)}
 }
 function loading(){
  const start=Date.now(),show=()=>status.textContent=L('本地分析中 · ','Reading locally · ')+Math.floor((Date.now()-start)/1000)+' s';
  show();timer=setInterval(show,500)
 }
 function result(r){
  if(r.error)throw Error(r.error);
  if(r.install){vision.hidden=false;status.textContent=L('需要安装本地助手组件。','Local assistant required.');return false}
  vision.hidden=true;return true
 }
 async function analyze(key){
  mode=key;loading();
  let r;
  if(analysis&&['both','visual'].includes(key)){
   if(key==='both'&&!analysis.zh){
    const response=await call('caption_chinese',analysis.text);
    if(response.error)throw Error(response.error);
    analysis.zh=response.zh;delete analysis.warning
   }
   r={...analysis,zh:key==='both'?analysis.zh:''}
  }else{
   r=payload?await call('read_drop',payload,key):await call('read_picture',path,key);
   if(r.source==='Qwen'&&['auto','both','visual'].includes(key))analysis=r
  }
  if(!result(r)||!active())return;
  original=words.value=r.text;neg.value=r.negative;seed.value=r.seed;more.open=!!(r.negative||r.seed);
  zh.hidden=!r.zh;zh.textContent=r.zh||'';
  status.textContent=r.source==='Qwen'?L('AI 推测 · 请核对人物和动作','AI estimate · Check people and gestures'):r.source+L(' · 已读取内嵌参数',' · Embedded parameters');
  if(key==='both'&&!r.zh)status.textContent=L('已保留英文，点「中英」重试中文摘要。','English retained. Select Bilingual to retry translation.');
  for(const b of modes.children)b.classList.toggle('picked',b.dataset.mode===key)
 }
 for(const [key,cn,en] of [['visual','整图','Full'],['both','中英','Bilingual'],['style','画风','Style'],['clothes','服装','Outfit'],['action','动作','Pose'],['scene','场景','Scene'],['framing','构图','Framing'],['auto','原参数','Metadata']]){
  const b=btn(modes,L(cn,en),()=>run(()=>analyze(key)),'pill');b.dataset.mode=key
 }
 modes.hidden=true;
 async function select(fileName,file=null){
  await run(async()=>{
   let next='',data='',src='';
   if(file){
    if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>20*1024*1024)throw Error(L('请拖入 20 MB 以内 PNG、JPEG 或 WebP','Use PNG, JPEG or WebP up to 20 MB'));
    src=await new Promise((ok,fail)=>{const reader=new FileReader();reader.onload=()=>ok(reader.result);reader.onerror=fail;reader.readAsDataURL(file)});data=src.split(',')[1]
   }else{next=await call('reference',fileName);if(!next)return;src=await call('ref_image',next)}
   if(!active())return;
   sourceName=fileName;path=next;payload=data;preview.hidden=!src;analysis=null;
   preview.onload=()=>{
    const ratio=preview.naturalWidth/preview.naturalHeight;
    if(!active()||!ratio)return;
    const options={square:1,landscape:1.5,portrait:2/3,wide:16/9,tall:9/16};
    aspect.value=Object.keys(options).sort((a,b)=>Math.abs(Math.log(options[a]/ratio))-Math.abs(Math.log(options[b]/ratio)))[0]
   };
   preview.src=src;
   words.value=original=zh.textContent='';params.text={};params.edit={};
   status.textContent='';vision.hidden=true;showSource();
   if(editingSource){editInput.focus();return}
   neg.value=seed.value='';more.open=false;await analyze('auto')
  })
 }
 root.ondragover=e=>{e.preventDefault();drop.classList.add('over')};
 root.ondragleave=()=>drop.classList.remove('over');
 root.ondrop=e=>{e.preventDefault();drop.classList.remove('over');const file=e.dataTransfer.files[0];if(file)select('',file)};
 root.onpaste=e=>{const f=e.clipboardData.files[0];if(f){e.preventDefault();select('',f)}};
 async function rewrite(){
  if(!words.value.trim()||!change.value.trim()||words.value.length>1300)throw Error(L('需要 1–1300 字的原描述和修改要求','Enter a caption (up to 1300 characters) and a change'));
  mode='revise';loading();const r=await call('revise_caption',words.value.trim(),change.value.trim());
  if(result(r)){words.value=r.text;change.value='';zh.hidden=true;status.textContent=L('已修改，请确认后绘制','Revised · Review before drawing')}
 }
 function revise(){return run(rewrite)}
 change.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)revise()};
 btn(tools,L('恢复原文','Reset text'),()=>{if(original)words.value=original},'quiet');
 async function submit(){
  if(!ready||!(editingSource?editInput:words).value.trim())throw Error(L('请先填写描述或修改指令','Enter a prompt or edit instruction'));
  let job;
  if(model.value==='moss_edit'){
   if(!path&&!payload)throw Error(L('请先选择要编辑的原图','Choose a source image first'));
   if(!path&&payload){
    const staged=await call('stage_drop',payload);
    if(staged.error)throw Error(staged.error);
    path=staged.path;
   }
   job=Object.assign(defaults(),{engine:'moss',mossEdit:true,reference:path,text:editInput.value.trim(),negativeExtra:neg.value.trim(),seed:seed.value.trim(),aspect:'',mode:quality.value,regional:false,vision:'off'});
  }else{
   job=Object.assign(defaults(),{engine:model.value,text:words.value.trim(),negativeExtra:neg.value.trim(),seed:seed.value.trim(),aspect:aspect.value,mode:quality.value,regional:false,vision:'off'});
  }
  const r=await call('submit',job);if(r.error)throw Error(r.error);
  if(active()){closeModal();expert();toast(L('已加入绘图队列','Queued'));poll()}
 }
 choose.focus();await modelInfo();if(name&&active())await select(name);
 else if(editingSource&&recipe?.reference){
  const src=await call('ref_image',recipe.reference);
  if(src&&active()){preview.src=src;preview.hidden=false;path=recipe.reference;showSource()}
 }
}
function details(){
 if(!meta)return;
 let m=modal('作品信息');m.append(el('b','',current),el('p','',meta.size.join(' × ')+' px    /    种子 '+(meta.seed||'未知')));
 if(d.choices['角色'])btn(m,'设为'+short(d.choices['角色'])+'的封面',async()=>{db.covers=await call('cover',d.choices['角色'],current);closeModal();toast('已更新角色封面')},'pill');
 let p=el('p','section',meta.text||meta.recipe.prompt||'没有可读取的提示词');p.style='max-height:260px;overflow:auto;user-select:text';m.append(p);
 if(meta.recipe.vision)showVision(m,meta.recipe.vision);
 let copyBar=el('div','bar');m.append(copyBar);
 btn(copyBar,'复制提示词',()=>copyText(meta.recipe.positive||meta.text||meta.recipe.prompt||'','已复制提示词'),'pill');
 btn(copyBar,L('图片反推','Image to prompt'),()=>pictureLab('anima',current),'pill','wand');
 btn(copyBar,L('MOSS 原图编辑','MOSS Edit'),()=>pictureLab('moss_edit',current),'pill','spark');
 if(meta.seed)btn(copyBar,'复制种子',()=>copyText(meta.seed,'已复制种子'),'pill');
 btn(m,'复用设置',restore,'primary','reset');btn(m,'用作参考',()=>setRef(current),'','photos');btn(m,'打开目录',()=>call('folder'),'','folder')
}
async function retouch(){
 if(editing||jobs.current)return toast('请等待当前任务结束');
 editing=true;let original=current;
 try{let result=await call('tool','edit',current);if(result.name){revision=-1;await selectArt(result.name);await startComparison(original)}}
 finally{editing=false}
}
function restore(){
 if(!meta)return;let active=meta,r=active.recipe||{},s=r.settings||{};
 if(s.engine==='moss')return pictureLab(s.mossEdit?'moss_edit':'moss','',r);
 if(r.edit)return toast('这是局部重绘作品，可先打开原图复用设置');
 if(!r.prompt&&!meta.text&&!r.multi)return toast('这张图没有生成记录');
 ask('复用画布设置','用这张作品的参数与提示词替换当前草稿？',()=>{
  let v=defaults(),parts=Object.values(r.fragments||{});
  v.text=r.description??(r.prompt||active.text||'').split('\n').filter(x=>!parts.includes(x)).join('\n');
  v.negativeExtra=r.negativeExtra||'';v.choices=r.choices||{};for(let key of Object.keys(v.choices))if(!db.catalog[key]?.[v.choices[key]])delete v.choices[key];
  v.multi=!!r.multi;if(v.multi)v.cast=r.cast.map(row=>row.map(t=>t==='不使用'?'':t));
  for(let k of ['mode','preset','splits','regional','enhance','face','hand','export','strength','trigger','fidelity','loras','rescaleCfg','aspect'])if(s[k]!==undefined)v[k]=s[k];
  v.seed=r.seed??active.seed;v.reference=r.reference||'';v.focus=r.focus||null;v.refMode=s.ref_mode||'角色';v.interaction=r.interaction||'各自动作';
  v.pack=s.lora&&s.lora!=='关闭'?s.lora:'';v.compiled=r.compiled??!r.prompt;d=v;const complete=loadPackSettings();undo=null;render();save();toast(complete?'已恢复创作设置':L('已恢复设置，跳过缺失或不兼容的增强包','Settings restored. Missing or incompatible add-ons skipped.'))
 })
}
function go(view){
 batchSelection=null;
 page=view;matches=null;++filterSeq;for(let k of ['home','album','stars'])$(k).classList.toggle('on',k===view);
 $('pageTitle').textContent={home:'画布',album:'图库',stars:'收藏'}[view];
 $('gallery').hidden=view==='home';$('workspace').hidden=view!=='home';
 if(view!=='home'){$('filter').value='';galleryLimit=32;$('gallery').scrollTop=0;gallery()}else fit()
}
let matches=null,filterSeq=0,filterTimer=0,batchSelection=null,recycling=false;
$('filter').oninput=()=>{
 batchSelection?.clear();
 const q=$('filter').value.trim(),ticket=++filterSeq;galleryLimit=32;clearTimeout(filterTimer);
 if(!q){matches=null;return gallery()}
 matches=null;gallery();
 filterTimer=setTimeout(async()=>{let names=await call('find',q);if(ticket===filterSeq){matches=new Set(names);gallery()}},240)
};
let galleryFilter='all';
function confirmBatch(){
 if(!batchSelection?.size||recycling)return;
 const selected=batchSelection,targets=[...selected],count=targets.length;
 const stars=targets.filter(([n])=>favs.includes(n)).length;
 const panel=modal(L(`将 ${count} 张作品移到回收站？`,`Move ${count} images to the Recycle Bin?`));
 panel.append(el('p','',L(`其中有 ${stars} 张收藏。图片将从图库、收藏和对话中移除，对话文字保留。可从系统回收站恢复。`,`Includes ${stars} favorites. Images disappear from the gallery, favorites and chats. Chat text stays. You can restore files from the Recycle Bin.`)));
 const list=el('div','batchNames');panel.append(list);
 for(const [name] of targets)list.append(el('div','',(favs.includes(name)?'♥  ':'')+name));
 const row=el('div','bar');panel.append(row);
 btn(row,L('取消','Cancel'),closeModal).focus();
 btn(row,L('确认移入回收站','Move to Recycle Bin'),async()=>{
  if(recycling||selected!==batchSelection)return closeModal();
  closeModal();recycling=true;gallery();
  let failed=0;
  try{
   for(const [name,time] of targets){
    try{await call('recycle',name,time);selected.delete(name)}
    catch{failed++}
   }
  }finally{
   recycling=false;revision=-1;
   if(batchSelection===selected&&!selected.size)batchSelection=null;
   if(page!=='home')gallery();
   toast(failed?L(`已移走 ${count-failed} 张，${failed} 张未移走，请检查作品是否已变化或被占用。`,`Moved ${count-failed}. ${failed} failed. Check for changed or locked files.`):L(`已将 ${count} 张作品移到回收站`,`Moved ${count} images to the Recycle Bin`))
  }
 },'batchDanger','trash')
}
function gallery(){
 $('galleryTitle').textContent=page==='stars'?'收藏作品':'作品图库';
 let bar=$('gallery').querySelector('.galleryChips');
 if(!bar){
  bar=el('div','galleryChips');
  $('gallery').insertBefore(bar,$('masonry'));
 }
 bar.replaceChildren();
 const kinds=[['all','全部'],['fav','仅收藏'],['detail','细化作品'],['local','局部修改']];
 for(const [id,label] of kinds){
  btn(bar,label,()=>{if(id!==galleryFilter)batchSelection?.clear();galleryFilter=id;galleryLimit=32;gallery()},galleryFilter===id?'on':'').disabled=recycling;
 }
 let box=$('masonry');release(box);
 let q=$('filter').value.trim().toLowerCase();
 let all=files.filter(([,n])=>{
  if(page==='stars'&&!favs.includes(n))return false;
  if(galleryFilter==='fav'&&!favs.includes(n))return false;
  if(galleryFilter==='detail'&&!n.startsWith('NekoCanvas_Detail_'))return false;
  if(galleryFilter==='local'&&!/^NekoCanvas_(Local|Edit)_/.test(n))return false;
  return !q||matches?.has(n);
 });
 const searching=q&&!matches;
 $('filter').disabled=recycling;
 bar.append(el('small','galleryCount',searching?L('搜索中…','Searching…'):L(all.length+' 张',all.length+' images')));
 $('batchBar')?.remove();
 const selection=batchSelection;
 let updateBatch;
 if(!selection){
  btn(bar,recycling?L('移除中…','Moving…'):L('批量删除','Batch delete'),()=>{batchSelection=new Map();gallery()},'batchStart','trash').disabled=!all.length||recycling
 }else{
  const available=new Map(all.map(([time,n])=>[n,time]));
  for(const [n,time] of selection)if(available.get(n)!==time)selection.delete(n);
  const tools=el('div','batchBar');tools.id='batchBar';box.before(tools);
  const counter=el('strong');counter.setAttribute('aria-live','polite');tools.append(counter);
  const toggle=btn(tools,'',()=>{
   if(selection.size===all.length)selection.clear();
   else for(const [time,n] of all)selection.set(n,time);
   for(const input of box.querySelectorAll('.batchCheck'))input.checked=selection.has(input.value);
   updateBatch()
  },'pill');
  toggle.disabled=recycling||!all.length;
  tools.append(el('div','grow'));
  btn(tools,L('取消','Cancel'),()=>{batchSelection=null;gallery()},'quiet').disabled=recycling;
  const del=btn(tools,L('移到回收站','Recycle'),confirmBatch,'batchDanger','trash');
  updateBatch=()=>{
   counter.textContent=recycling?L('移除中…','Moving…'):L(`已选 ${selection.size} 张`,`${selection.size} selected`);
   toggle.textContent=selection.size&&selection.size===all.length?L('取消全选','Clear selection'):L(`全选当前结果（${all.length}）`,`Select all results (${all.length})`);
   del.disabled=!selection.size||recycling
  };
  updateBatch()
 }
 for(let [time,n] of all.slice(0,galleryLimit)){
  let card=el(selection?'label':'article','piece');box.append(card);thumb(card,n,460);
  if(selection){
   const check=el('input','batchCheck');check.type='checkbox';check.value=n;check.checked=selection.has(n);check.disabled=recycling;
   check.setAttribute('aria-label',n);
   check.onchange=()=>{if(check.checked)selection.set(n,time);else selection.delete(n);updateBatch()};
   card.append(check)
  }else card.firstChild.onclick=()=>{go('home');selectArt(n)};
  let r=el('div','bar');card.append(r);r.append(el('small','',n.replace('NekoCanvas_','').replace(/_?\.png$/,'')),el('div','grow'));
  if(!selection)btn(r,'',()=>favorite(n),favs.includes(n)?'liked':'','heart');
  else if(favs.includes(n))r.append(el('span','liked','♥'))
 }
 if(!all.length&&!searching)box.append(el('p','','这里还没有作品。'));$('more').hidden=all.length<=galleryLimit
}
function settings(){
 let m=modal('设置与帮助');m.append(el('b','','NekoCanvas   /   v2.8.1'),el('p','','本地创作 · Anima + ComfyUI\n当前草稿自动保存在本机。高清导出和细化选项收在「高级设置」。'));
 let row=el('div','section');m.append(row);
 optionsPanel(m);
 btn(row,'打开图片目录',()=>call('folder'),'','folder');btn(row,'本机检查与安装指南',setupGuide,'','info');
 m.append(el('p','','快捷键　Ctrl + Enter 生成　·　F 专注　·　Esc 返回\n滚轮缩放，按住拖动画布。双击切换适应 / 原始比例。'));
 btn(m,'打开经典版',()=>{call('classic');closeModal()},'primary');m.append(el('p','','经典版仍提供原有的预设封面管理和批量工作流程。两版共享图库和已安装资源。'))
}
function issues(){
 let t=[d.text,...Object.entries(d.choices).filter(([k,v])=>!d.multi||['场景','画风'].includes(k)).map(([k,v])=>db.catalog[k]?.[v])].join(' ').toLowerCase(),tips=[];
 if(/full body|全身/.test(t)&&/upper body|close[- ]?up|特写|半身/.test(t))tips.push('全身和近景同时出现，可能裁掉脚部。请选择一种构图。');
 if(/eyes closed|closed eyes|闭眼/.test(t)&&/looking at viewer|直视镜头|catchlights/.test(t))tips.push('闭眼与直视、眼神光冲突，请检查表情和面部细节。');
 if(d.multi&&/\bsolo\b|单人照|仅一人/.test(t))tips.push('多人合绘中出现单人描述，可能缺少人物。');
 if(d.multi&&d.interaction!=='各自动作'&&d.cast.some(p=>p[1]))tips.push('互动姿势将优先于单独选择的动作。');
 return tips
}
async function review(){
 let response=await call('inspect_prompt',d),m=modal('检查描述');
 if(response.error){m.append(el('p','',response.error));return}
 let tips=issues();
 m.append(el('p',tips.length?'pill':'',tips.join('\n')||'未发现常见的构图、人数或视线冲突。'));
 for(let person of response.people)m.append(el('p','section',person));
 let raw=el('p','section',response.text||'已使用人物和互动设置');raw.style='user-select:text;max-height:280px;overflow:auto';m.append(raw);
 m.append(el('p','','这里展示预设和手写描述。生图时会再补充角色特征与质量词。'));
 const preview=btn(m,L('查看模型提示词','Model prompts'),()=>previewModel(m,preview));preview.id='modelPreview';
 btn(m,'返回编辑',closeModal,'primary')
}
async function generate(approved=false){
 let tips=issues();if(!approved&&tips.length)return ask('仍然生成吗？',tips.join('\n'),()=>generate(true));
 if(editing)return toast('请先完成局部重绘');
 const {checks}=await call('setup',prefs.lang);
 const needsRef=d.reference&&!d.multi;
 const quality=d.mode==='精细插画'?'精细插画':'快速预览';
 const fallback=quality==='精细插画'?'快速预览':'精细插画';
 if(!checks['文本编码']||!checks['图像解码']||(needsRef&&!checks['参考图'])||(!needsRef&&!checks[quality]&&!checks[fallback])){
  toast(L('缺少生成所需的模型，请查看检查结果。','Required model files are missing. See diagnostics.'));
  return setupGuide()
 }
 if(!needsRef&&!checks[quality]){
  const m=modal(L('当前画质需要额外模型','Model required'));
  m.append(el('p','',L('未找到「'+quality+'」模型。可以改用已安装的「'+fallback+'」，或运行 Setup-NekoCanvas.bat 补装模型。',
   'This quality setting requires another model. Switch to the installed model or run Setup-NekoCanvas.bat.')));
  const bar=el('div','bar');m.append(bar);
  btn(bar,L('返回','Back'),closeModal,'quiet');
  btn(bar,L('改用'+fallback+'生成','Switch to '+english(fallback)+' and draw'),()=>{
   d.mode=fallback;d.enhance=false;closeModal();update();generate(true)
  },'primary');
  return
 }
 let result=await call('submit',d);if(result.error)return toast(result.error);
 go('home');toast(L('任务 #'+result.id+' 已加入生成队列','Job #'+result.id+' queued'));await poll()
}
function openQueue(){modal('生成队列','queue');drawQueue()}
function drawQueue(){
 let m=$('inside');m.replaceChildren();
 for(let [type,rows] of [['正在生成',jobs.current?[jobs.current]:[]],['等待中',jobs.pending||[]],['最近任务',jobs.recent||[]]]){
  if(!rows.length)continue;
  m.append(el('b','',type));for(let j of rows){
   let box=el('div','section');m.append(box);box.append(el('b','','#'+j.id+'　'+j.title+' · '+j.count+' 张'));
   if(type==='等待中'){btn(box,'优先',()=>call('control',j.id,'top'));btn(box,'取消',()=>call('control',j.id,'stop'))}
   else box.append(el('p','',j.message));
   if(type==='正在生成'&&j.count>1)btn(box,j.stop?'本张完成后停止':'停止本组',()=>call('control',j.id,'stop'))
  }
 }
 if(!m.childElementCount)m.append(el('p','','暂无任务。点击生成图片，工作台会按顺序完成每组设置。'))
}
let polling=false,lastJob=0;
async function poll(){
 if(polling)return;polling=true;
 try{
  jobs=await call('status',revision,revision<0||ticks++%4===0||!!jobs.current);
  if(jobs.files!==null){
   files=jobs.files;if($('dialog').open)$('results')?.onGalleryChange?.();refreshCards();revision=jobs.revision;film();if(page!=='home')gallery();
   if(!current||!files.some(([t,n])=>current===n&&t===stamp))await selectArt(files[0]?.[1]||'')
   if(before&&!files.some(([,n])=>n===before))endComparison()
  }
  let j=jobs.current;
  $('qty').textContent=jobs.pending.length+Number(!!j);$('genLabel').textContent=j?'加入队列':'生成图片';
  $('progress').hidden=!j;
  if(j){$('progress').style.setProperty('--pct',j.step+'%');$('progress').lastElementChild.textContent=(j.count>1?(j.position||1)+'/'+j.count+' · ':'')+j.message}
  if(jobs.output&&jobs.output.name!==latest){latest=jobs.output.name;await selectArt(latest);revision=-1}
  let done=jobs.recent[0];if(done&&lastJob!==done.id){lastJob=done.id;
  if(done.id===lastDream?.id&&!dreamBusy){
   dreamNote(done.message);
   if(done.vision)btn($('dreamInfo'),L('看报告','Report'),()=>visionReport(done),'quiet');
   if(done.image===current)meta=await call('info',current)
  }
  toast(done.error?done.message:'任务 #'+done.id+' '+done.message)}
  syncRoom();if(dialogName==='queue')drawQueue();refreshFitting()
 }finally{polling=false}
}
document.addEventListener('keydown',e=>{
 if($('dialog').open||document.body.classList.contains('chatting'))return;
 if(e.ctrlKey&&e.key==='Enter'){e.preventDefault();generate();return}
 if(['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName))return;
 if(e.key==='Escape'){if(batchSelection){if(!recycling){batchSelection=null;gallery()}return}if(before)endComparison();else if(document.body.classList.contains('wide'))wide();else go('home')}
 if(['ArrowLeft','ArrowRight'].includes(e.key)&&page==='home'&&!before){
 let i=files.findIndex(x=>x[1]===current),next=i+(e.key==='ArrowRight'?1:-1);
 if(i>=0&&files[next]){selectArt(files[next][1]);$('film').children[next]?.scrollIntoView({block:'nearest',inline:'nearest'})}
}
 if(e.key.toLowerCase()==='f'&&page==='home'&&!e.ctrlKey)wide()
});
window.addEventListener('pywebviewready',async()=>{
 api=window.pywebview.api;db=await api.init();d=Object.assign(defaults(),db.draft);loadPackSettings();favs=await api.favorites();
 render();await poll();setInterval(poll,520);startTour();await initRoom();window.ready=true
});

let downloading=false,searchRun=0,activeChannel='cn';
const providerLabel={modelscope:'魔搭直连','hf-mirror':'HF镜像',huggingface:'HF',civitai:'Civitai',local:'本机'};
function inChatStudio(){return document.body.classList.contains('chatting')&&typeof roomLoras!=='undefined'}
function canStackPack(name){
 const active=inChatStudio()?roomLoras:d.loras||[];
 return active.length<3&&!active.some(x=>x.name===name)
}
async function openPacks(previous=null){
 if(downloading)return toast('请等待当前下载结束');
 activeChannel=db.channel||'cn';
 let m=modal(L('增强包库','Add-on library'),'packs'),q=el('input');q.type='search';q.placeholder='输入关键词，或粘贴 魔搭 / HF镜像 / Civitai 链接';
 q.value=previous?.input??(inChatStudio()||d.multi?'':short(d.choices['角色']));let line=el('div','bar packSearch');m.append(line);line.append(q);
 let find=btn(line,'搜索',()=>search(q.value.trim()),'primary');
 let chRow=el('div','channelTabs');m.append(chRow);
 const channels=[['cn','国内直连（推荐）'],['modelscope','魔搭 ModelScope'],['hf-mirror','HF 镜像'],['global','Civitai 国际源']];
 function drawChannels(){
  chRow.replaceChildren();
  for(const [id,label] of channels)btn(chRow,label,async()=>{activeChannel=id;db.channel=id;drawChannels();search(lastQuery);await call('set_channel',id)},activeChannel===id?'on':'')
 }
 drawChannels();
 let bar=el('div','bar packActions');m.append(bar);
 let catFilter=previous?.category||'all',lastRows=[],installedMode=false;
 const featured=btn(bar,'精选',()=>{q.value='';search(null)});
 const hot=btn(bar,'热门',()=>{q.value='';search('')});
 btn(bar,'本机已装',showInstalled,'pill');
 bar.append(el('div','grow'));
 btn(bar,'导入文件',async()=>{closeModal();let result=await call('tool','packs',q.value);if(result.pack)await acceptPack(result.pack,false)},'quiet','folder');
 btn(bar,'导入文件夹',async()=>{let result=await call('tool','packs_folder','');if(result.packs?.length){db=await call('init');toast('已导入 '+result.packs.length+' 个 Anima 增强包');showInstalled()}},'quiet','folder');
 btn(bar,'打开目录',()=>call('lora_folder'),'quiet','folder');
 let catBar=el('div','styleChips');m.append(catBar);
 function drawCats(){
  catBar.replaceChildren();
  for(const [id,label] of [['all','全部类别'],['画风','画风'],['增强','质感增强'],['角色','角色']]){
   btn(catBar,label,()=>{catFilter=id;drawCats();if(!installedMode&&lastRows.length)renderRows(lastRows)},catFilter===id?'on':'');
  }
 }
 drawCats();
 const shortcuts=el('div','styleChips');m.insertBefore(shortcuts,catBar);
 for(const word of ['画风','水彩','高清','细节','原神','明日方舟','绝区零']){
  btn(shortcuts,word,()=>{q.value=word;search(word)})
 }
 let note=el('p','', '仅显示 Anima 候选，默认走国内直连通道。请核对作品与作者说明。'),grid=el('div','packGrid');m.append(note,grid);
 let lastQuery=null,pendingSearch=null;
 q.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)search(q.value.trim())};
 function renderRows(rows){
  grid.replaceChildren();grid.classList.remove('installedList');
  const shown=catFilter==='all'?rows:rows.filter(item=>(item.category||'')===catFilter);
  note.textContent=!shown.length?'当前筛选下没有结果，试试切换类别或通道。':shown.length+' 个候选 · 点击查看版本、触发词与一键叠加';
  let waiting=[];
  for(let item of shown){
   let b=btn(grid,'',()=>packDetail(item,{input:q.value,query:lastQuery,category:catFilter}),'packTile');b.title=item.title;
   let cover=el('div','poster');b.append(cover);
   cover.innerHTML='<svg viewBox="0 0 64 64"><use href="#cat"/></svg>';
   let meta=el('div','packMeta');b.append(meta);meta.append(el('b','',item.title),el('small','',item.name.replace(/\.safetensors$/i,'')),el('small','',(item.installed?'已安装 · ':'')+item.size+' MB · '+(item.strength||.65)));
   let badges=el('div','packBadges');meta.append(badges);
   if(item.category)badges.append(el('em','',item.category));
   if(item.provider)badges.append(el('em','',providerLabel[item.provider]||item.provider));
   if(item.preview)waiting.push([item,cover])
  }
  async function load(){while(waiting.length&&waiting[0][1].isConnected&&!installedMode&&dialogName==='packs'){
    let [item,cover]=waiting.shift(),src=await call('poster',item.id);
    if(src){let img=el('img');img.src=src;cover.replaceChildren(img)}
  }}
  load();load()
 }
 async function showInstalled(){
  pendingSearch=null;
  hot.classList.remove('primary');featured.classList.remove('primary');
  installedMode=true;catBar.hidden=true;find.disabled=false;
  const ticket=++searchRun;
  grid.replaceChildren();note.textContent=L('正在检查本机增强包…','Checking installed add-ons…');
  const fresh=await call('init');
  if(ticket!==searchRun||!grid.isConnected||dialogName!=='packs')return;
  db=fresh;grid.classList.add('installedList');
  const entries=Object.entries(db.packMeta||{});
  note.textContent=entries.length?'本机已安装 '+entries.length+' 个增强包 · 支持直接选用、叠加或联网补触发词':'本机还没有增强包，点「精选」下载或「导入文件」。';
  for(const [name,info] of entries){
   const card=el('div','installedCard');grid.append(card);
   const head=el('div','bar');card.append(head);
   head.append(el('b','',info.title||name),el('div','grow'));
   head.append(el('em',info.compatible?'okBadge':'warnBadge',info.compatible?'Anima ✓':(info.architecture||'不兼容')));
   if(info.needs_clip)head.append(el('em','clipBadge','CLIP'));
   const sub=el('small','',name+'  ·  '+(info.category||'角色')+'  ·  '+(info.size_mb||'?')+' MB  ·  推荐 '+(info.strength||.65));
   card.append(sub);
   if(info.suggested_triggers?.length){
    const tr=el('div','triggerRow');card.append(tr);
    for(const w of info.suggested_triggers.slice(0,5))tr.append(el('span','trigChip',w));
   }
   const acts=el('div','bar');card.append(acts);
   if(!canUsePack(name)){
    acts.append(el('small','',info.reason||L('不支持此增强包，请选择 Anima 格式。','Choose a compatible Anima add-on.')));
    continue
   }
   btn(acts,'选用',()=>acceptPack(name,false,info.strength,info.category,info.keyword),'primary');
   btn(acts,'叠加',()=>acceptPack(name,true,info.strength,info.category,info.keyword)).disabled=!canStackPack(name);
   const hashBtn=btn(acts,'查哈希补词',async()=>{
    hashBtn.disabled=true;hashBtn.textContent='查询中…';
    try{
     const res=await call('refresh_pack_hash',name);
     if(ticket!==searchRun||!hashBtn.isConnected||dialogName!=='packs')return;
     db.packMeta=res.packMeta;db.keywords=res.keywords;
     toast(res.found?'已补全官方名称与触发词':'未在 Civitai 查到此哈希（可离线使用）');
     showInstalled();
    }catch(e){toast(String(e));hashBtn.disabled=false;hashBtn.textContent='查哈希补词'}
   },'quiet');
  }
 }
 async function search(query){
  const requestKey=JSON.stringify([activeChannel,query]);
  if(query!==lastQuery||((query===''||query===null)&&catFilter!=='all')){catFilter='all';drawCats();if(lastRows.length&&pendingSearch===requestKey){renderRows(lastRows);note.textContent+=' · 正在更新…'}}
  if(pendingSearch===requestKey)return;
  pendingSearch=requestKey;
  hot.classList.toggle('primary',query==='');featured.classList.toggle('primary',query===null);
  installedMode=false;catBar.hidden=false;lastQuery=query;lastRows=[];
  const ticket=++searchRun,channel=activeChannel;
  const valid=()=>ticket===searchRun&&grid.isConnected&&dialogName==='packs';
  note.textContent=query===''?'正在更新热门增强包…':'正在查找增强包…';grid.replaceChildren();grid.classList.remove('installedList');find.disabled=false;
  let res,local=[];
  try{
   if(query!==null&&!query.includes('://')){
    const known=await call('library',null,channel);
    if(!valid())return;
    local=(known.rows||[]).filter(r=>[r.title,r.category,r.name,...r.words].join(' ').toLowerCase().includes(query.toLowerCase()));
    if(local.length){lastRows=local;renderRows(local);note.textContent='先显示精选匹配 · '+(query===''?'正在更新热门榜…':'正在联网搜索…')}
   }
   res=await call('library',query,channel)
  }
  catch(e){res={error:e.message||String(e)}}
  if(!valid())return;
  pendingSearch=null;
  if(res.error){note.textContent=(local.length?'已保留精选结果 · ':'')+res.error;return}
  const remote=res.rows||[],ids=new Set(remote.map(r=>r.id));
  lastRows=[...remote,...local.filter(r=>!ids.has(r.id))];
  if(!lastRows.length){note.textContent='没有找到，试试英文短名、切换通道或粘贴作者链接。';return}
  renderRows(lastRows)
  if(catFilter==='all'&&query!==null&&!query.includes('://')){
   note.textContent=(query===''?'热门 · ':res.term&&res.term!==query?res.term+' · ':'')+remote.length+' 个在线候选'+(lastRows.length>remote.length?' · 另含精选匹配':'')
  }
 }
 search(previous?.query??null);q.focus();q.select()
}
async function acceptPack(name,stack=false,strength=null,category='',keyword=null){
 db=await call('init');
 if(!canUsePack(name))return toast(L('此增强包不可用，请检查安装与兼容性。','Unavailable or incompatible add-on.'));
 if(stack&&!canStackPack(name))return toast(L('已选过此增强包或已选满 3 层。','Already selected or all 3 slots in use.'));
 const info=db.packMeta?.[name]||{};
 const entry={name,strength:strength??info.strength??.65,trigger:keyword??info.keyword??db.keywords[name]?.keyword??'',kind:category||info.category||''};
 if(inChatStudio()){
  roomLoras=stack?[...roomLoras,entry]:[entry];
  if(typeof saveChatPrefs==='function')saveChatPrefs();
  if(typeof updateStyleCapsule==='function')updateStyleCapsule();
  toast(stack?'已叠加到对话画室':'已应用到对话画室');
  if(typeof openChatStyle==='function')openChatStyle();else closeModal();
  return
 }
 d.loras=stack?[...d.loras,entry]:[entry];
 d.reference='';d.focus=null;syncPackFields();update();packDialog()
}
function packDetail(item,query){
 let m=modal('增强包详情','pack');let panel=el('div','packDetail');m.append(panel);
 let cover=el('div','poster');panel.append(cover);cover.innerHTML='<svg viewBox="0 0 64 64"><use href="#cat"/></svg>';
 if(item.preview)call('poster',item.id).then(src=>{if(src){let img=el('img');img.src=src;cover.replaceChildren(img)}});
 let body=el('div');panel.append(body);body.append(el('h3','',item.title),el('p','',[item.version,item.category,providerLabel[item.provider]||item.provider,item.size+' MB','推荐 '+((item.strength)||.65)].filter(Boolean).join('  ·  ')),el('small','',item.name));
 let value=el('input');value.placeholder='触发词（没有可留空）';value.value=item.words[0]||db.keywords[item.name]?.keyword||'';body.append(value);
 if(item.words.length>1)body.append(chooseSelect(item.words,value.value,t=>value.value=t));
 let note=el('p','','公开包可直接下载。需登录时选择浏览器下载，软件会等待并校验下载目录中的文件。');
 m.append(note);
 let bar=el('div','bar packActions');m.append(bar);
 let use=btn(bar,item.installed?'选用':'下载并选用',()=>start('direct',false),'primary');
 if(canStackPack(item.name))btn(bar,item.installed?'叠加选用':'下载并叠加',()=>start('direct',true));
 btn(bar,'浏览器下载',()=>start('browser',false));btn(bar,'选文件',()=>start('file',false));btn(bar,'作者页面',()=>call('download',item.id,'source',''));
 let stop=btn(m,'取消等待',()=>call('download_state',true),'quiet');stop.hidden=true;
 let prev=btn(m,'返回列表',()=>openPacks(query),'quiet');
 async function start(mode,stack){
  if(downloading)return;
  downloading=true;bar.hidden=prev.hidden=true;stop.hidden=false;
  note.textContent=mode==='browser'?'请在作者页面下载此版本，正在等待系统下载目录…':mode==='file'?'请选择对应版本的文件':'正在核对文件并准备下载…';
  let timer=setInterval(async()=>{let n=await call('download_state',false);if(n&&downloading)note.textContent='已下载 '+n+'%'},450);
  try{
   let r=await call('download',item.id,mode,value.value.trim());
   if(r.error){note.textContent=r.error;if(r.restricted){use.textContent='浏览器下载';use.onclick=()=>start('browser',stack)}return}
   if(r.name)await acceptPack(r.name,stack,r.strength||item.strength,r.category||item.category,r.keyword||value.value.trim())
  }finally{clearInterval(timer);downloading=false;bar.hidden=prev.hidden=false;stop.hidden=true}
 }
}
function newPerson(){
 let m=modal('添加自定义角色'),fields=['角色中文名','英文标签','所属作品','辨识特征'].map(k=>row(m,k,el('input')));
 fields[3].placeholder='发型、瞳色、配饰等';let note=el('p','','同名自定义角色会更新，请确认拼写。');m.append(note);
 btn(m,'保存到角色库',async()=>{
  let result=await call('add_person',fields.map(f=>f.value));
  if(result.error){note.textContent=result.error;return}
  db.catalog['角色']=result.people;picker('角色')
 },'primary')
}


async function setupGuide(){
 const m=modal('本机检查与安装指南'),s=await call('setup',prefs.lang);
 m.append(el('small','',s.root+' · 仅检查文件和组件是否存在'));
 let checks=el('div','checkGrid');m.append(checks);
 for(let [name,ok] of Object.entries(s.checks))checks.append(el('span',ok?'ok':'',name+(ok?'  ✓':'  未找到')));
 const content=el('article','guide');m.append(content);
 let code=false;
 for(let line of s.guide.split('\n')){
  if(line.startsWith('```')){code=!code;continue}
  if(!line.trim())continue;
  if(line.startsWith('#')){content.append(el('h3','',line.replace(/^#+ /,'')));continue}
  if(code){content.append(el('pre','',line));continue}
  let item=el('p'),index=0;
  for(let link of line.matchAll(/\[([^\]]+)\]\((https:\/\/[^)]+)\)/g)){
   item.append(line.slice(index,link.index));btn(item,link[1],()=>call('guide_link',link[2]));index=link.index+link[0].length
  }
  item.append(line.slice(index));content.append(item)
 }
}

let directorUndo=null;
const example16='右边是千早爱音穿格纹背带裙，挥手，左边是丰川祥子穿深蓝风衣，微笑，雨后街道，正面全身';
async function directScene(sample=false,translated=null){
 const before=JSON.stringify(d),source=translated?.source||(sample?example16:d.text.trim());
 const plan=translated||(source?await call('direct',source):null);
 if(before!==JSON.stringify(d))return;
 const m=modal(L('智能拆解','Scene planner'),'director');
 const note=t=>m.append(el('p','',t));
 if(!plan||plan.error){
  note(plan?.error||L('先写名字，再写这个人的穿着和动作。用逗号分隔细节。','Write each name before their outfit and action. Separate details with commas.'));
  note(example16);
  btn(m,L('预览这个例子','Preview example'),()=>directScene(true),'primary');
  return
 }
 note(source);
 const single=plan.choices['角色'],group=plan.cast.length>0;
 const people=group?plan.cast:single?[[single,...['动作','表情','服装'].map(k=>plan.choices[k])]]:[];
 if(!people.length&&d.multi&&['动作','表情','服装'].some(k=>plan.choices[k])){
  note(L('合绘请在动作、表情或服装前写上人物名字。','Add names before individual details in group mode.'));return
 }
 const cards=el('div','directorCards');m.append(cards);
 people.forEach(([name,...details],i)=>{
  const item=el('div','directorPerson'),box=el('div','directorFace'),info=el('div');
  cards.append(item);item.append(box,info);portrait(box,name);
  info.append(el('small','',group?L('从左起 ','From left ')+(i+1):L('主角','Lead')),el('b','',short(name)),el('span','',details.filter(Boolean).map(short).join(' · ')||L('自由发挥','Open')))
 });
 const shared=['场景','画风',...(!people.length?['动作','表情','服装']:[])].map(k=>plan.choices[k]).filter(Boolean);
 if(shared.length)note(shared.join('  /  '));
 let english;
 if(translated){
  note(L('英文提示词 · 可直接修改，请核对人物、否定和左右手','Edit English · Check names, negations and hands'));
  english=el('textarea','writerEnglish');english.value=plan.text;m.append(english);
 }else if(plan.text)note(L('保留描述 · ','Remaining · ')+plan.text);
 if(!translated&&plan.text===source&&!shared.length&&!people.length){note(L('没有匹配到预设，试试下方示例。','No match. Try this example.'));btn(m,L('预览示例','Preview example'),()=>directScene(true));return}
 const changed=group||single&&(d.multi||single!==d.choices['角色']);
 if(changed)note(L('将重新设置人物与站位，解除参考图和增强包。未指定的场景与画风会保留。','Replaces people and positions, clears reference and pack. Keeps unspecified scene and style.'));
 if(plan.interaction)note(L('互动优先于个人动作 · ','Overrides individual poses · ')+plan.interaction);
 let walking;
 if(translated&&group&&!plan.interaction&&!people.some(r=>r[1])&&/并肩走|并肩散步|一起散步/.test(source)&&!/不|不要|特写|半身|近景/.test(source)){
  walking=el('input');walking.type='checkbox';walking.checked=true;
  row(m,L('并肩散步 · 全身优先，关闭分区（可能混淆左右）','Full-body walk · turn off regions (positions may vary)'),walking)
 }
 const apply=interaction=>{
  if(english)plan.text=english.value.trim();
  directorUndo=JSON.parse(before);undo=null;
  if(changed){
   d.choices=Object.fromEntries(Object.entries(d.choices).filter(([k])=>['场景','画风'].includes(k)));
   Object.assign(d,{multi:group,splits:[],cast:group?plan.cast:defaults().cast,interaction,reference:'',focus:null,pack:'',trigger:'',loras:[]});
  }
  if(walking?.checked){d.regional=false;d.interaction='并肩散步'}
  Object.assign(d.choices,plan.choices);d.text=plan.text;
  closeModal();update();toast(L('已应用，可在智能拆解旁撤销','Applied. Undo beside Scene planner.'))
 };
 const bar=el('div','bar');m.append(bar);
 btn(bar,L('应用到画布','Apply'),()=>apply(plan.interaction||'各自动作'),'primary','wand').id='applyScene';
 if(plan.interaction&&people.some(r=>r[1]))btn(bar,L('仅用个人动作','Individual poses only'),()=>apply('各自动作'));
 btn(bar,L('返回编辑','Back'),closeModal)
}
function restoreScene(){
 if(!directorUndo)return;
 if(!confirm(L('恢复到拆解前？之后的编辑也会撤销。','Restore the draft before planning and discard later edits?')))return;
 d=directorUndo;directorUndo=null;undo=null;update()
}
async function previewModel(m,b){
 b.disabled=true;b.textContent=L('正在整理…','Preparing…');
 const res=await call('preview_prompt',d);
 if(!b.isConnected)return;
 b.remove();
 if(res.error){m.append(el('p','',res.error));return}
 function section(title,value){
  const part=el('details','modelText');part.append(el('summary','',title),el('p','',value));m.append(part);return part
 }
 res.regions.forEach((txt,i)=>section(L('从左起 · ','From left · ')+(i+1),txt).open=true);
 section(L('正向提示词','Positive'),res.positive).open=!res.regions.length;
 section(L('负向提示词','Negative'),res.negative);
 m.querySelector('.modelText')?.scrollIntoView({block:'nearest'})
}

let writerChoice=null;
async function openWriter(){
 const panel=modal(L('猫猫助手 · 本地英文提示词','Local English prompts'),'writer');
 const content=el('div','writerPanel');panel.append(content);
 const status=await call('writer_status');
 if(!content.isConnected)return;
 writerChoice??=status.active||status.ready[0]||'4';
 const before=JSON.stringify(d);
 const src=d.text.trim()||'放学后的雨天，祥子害羞地撑着伞，爱音开心地挽着祥子的手臂，两人并肩走在街上。';
 content.append(el('b','',d.text.trim()?L('你的描述','Your brief'):L('试试这个例子','Try an example')),el('p','',src));
 const options=el('div','writerOptions'),hint=el('p'),bar=el('div','bar');
 content.append(options,hint,bar);
 const modelLabels={
  '0.8':L('轻量 · 533 MB','Light · 533 MB'),
  '2':L('均衡 · 1.28 GB','Balanced · 1.28 GB'),
  '4':L('推荐精解 · 2.74 GB','Recommended · 2.74 GB'),
  '9':L('旗舰精解 · 5.68 GB','Flagship · 5.68 GB'),
 };
 function refresh(){
  options.replaceChildren();bar.replaceChildren();
  for(const n of ['0.8','2','4','9']){
   const b=btn(options,'Qwen3.5 · '+n+'B',async()=>{
    writerChoice=n;
    if(status.ready.includes(n)){
     try{const sel=await call('writer_select',n);status.active=sel.active||n}catch{}
    }
    refresh()
   },writerChoice===n?'selected':'');
   b.append(el('small','',modelLabels[n]+(status.ready.includes(n)?'  ✓':'')+(status.active===n?L(' · 当前',' · active'):'')))
  }
  const n=writerChoice,install=!status.ready.includes(n);
  hint.textContent=status.busy?L('助手正在工作，请稍后重开','Busy, reopen shortly'):install?
   L('首次安装从国内镜像或 Hugging Face 下载模型与 CPU 程序（约 28 MB）。纯 CPU 运行不占显存。','Downloads model and CPU runtime (~28 MB) from mirror or Hugging Face. Runs on CPU without using VRAM.'):
   L('本机 CPU 运行 · 无需密钥。已选模型将同时用于对话生图。','Local CPU · No key. Active model is also used in chat.');
  const start=btn(bar,install?L('一键安装','Install'):L('生成英文预览','Preview English'),async()=>{
   for(const b of content.querySelectorAll('button'))b.disabled=true;
   hint.textContent=install?L('正在下载并校验…','Downloading…'):L('正在整理英文描述…','Writing…');
   const tick=install?setInterval(async()=>{const s=await call('writer_status');if(content.isConnected&&s.busy)hint.textContent=L('下载与校验 ','Installing ')+s.progress+'%'},1000):null;
   try{
    const result=await call('writer_run',n,src,install);
    if(!content.isConnected)return;
    if(result.error){hint.textContent=result.error;return}
    if(install){
     if(!status.ready.includes(n))status.ready.push(n);
     try{const sel=await call('writer_select',n);status.active=sel.active||n}catch{}
     refresh();return
    }
    if(JSON.stringify(d)!==before){hint.textContent=L('草稿已变更，请重试','Draft changed. Retry.');return}
    result.source=src;await directScene(false,result)
   }finally{
    clearInterval(tick);for(const b of content.querySelectorAll('button'))b.disabled=false
   }
  },'primary','wand');start.id='runWriter';start.disabled=status.busy;
  btn(bar,L('仅用规则拆解','Rules only'),()=>directScene())
 }
 refresh()
}

let lastDream=null,dreamBusy=false;
function dreamNote(message){
 const info=$('dreamInfo');info.hidden=false;info.replaceChildren(el('span','',message));
 if(lastDream&&!dreamBusy)btn(info,L('继续改','Refine'),refineDream,'quiet').id='refineDream'
}
function refineDream(){
 const m=modal(L('接着上一句改','Refine last brief'),'refine');
 m.append(el('p','',lastDream.history.join('\n→ ')));
 const field=el('textarea','writerEnglish');field.id='revisionText';
 field.placeholder=L('比如：背景换成海边，其他不变','Example: change the setting to the beach');
 m.append(field,el('p','',L('沿用上次的种子重新画，构图可能变化。换角色请重新描述。','Redraw with the previous seed. Composition may change. Use a new brief to change cast.')));
 const details=el('details','modelText');
 details.append(el('summary','',L('查看上次的英文描述','Previous English caption')),el('p','',lastDream.plan.text),el('p','',lastDream.plan.negativeExtra));m.append(details);
 btn(m,L('修改并画一张','Revise and draw'),()=>{if(field.value.trim()){closeModal();dream(field.value.trim())}},'primary','spark').id='reviseDraw';
 field.focus()
}
async function dream(change=''){
 if(dreamBusy||editing)return toast(L('请先完成当前操作','Finish the current operation first'));
 const prior=change?lastDream:null,brief=change||d.text.trim();
 if(!brief){$('input').focus();return dreamNote(L('先写一句想画的画面，例如「祥子在图书馆挥手，全身照」。','Describe your scene first.'))}
 const before=d.text;
 dreamBusy=true;$('dream').disabled=true;
 let message=L('正在理解人物和画面…','Planning the scene…');
 dreamNote(message);
 try{
  const status=await call('writer_status');
  if(!status.ready.length){
   message=L('首次使用需要本地助手。','Install the local assistant first.');
   return ask(L('安装轻量助手？','Install local assistant?'),L('从 GitHub 和 Hugging Face 下载约 561 MB，完成后自动画一张。','Download about 561 MB from GitHub and Hugging Face, then draw one image.'),async()=>{
    if(dreamBusy)return;
    dreamBusy=true;dreamNote(L('正在安装…','Installing…'));
    try{
     const result=await call('writer_run','0.8','',true);
     if(result.error)return dreamNote(result.error)
    }finally{dreamBusy=false}
    if(before===d.text)await dream(change);else dreamNote(L('安装完成，请按新描述生成','Ready. Draw your new brief.'))
   })
  }
  const plan=await call('imagine',brief,prior?.plan||null);
  if(plan.error){message=plan.error;return}
  if(!change&&before!==d.text){message=L('描述已修改，未提交旧内容。','Brief changed. Nothing queued.');return}
  const job=await buildDrawing(plan,status,prior,d.mode);
  if(!change&&before!==d.text){message=L('内容已变更，请重新生成','Brief changed. Please retry.');return}
  const result=await call('submit',job);
  if(result.error){message=result.error;return}
  lastDream={id:result.id,plan,mode:job.mode,seed:job.seed,history:[...(prior?.history||[]),brief]};
  message='#'+result.id+' · '+L('已排队','Queued')+' · '+(plan.cast.map(r=>short(r[0])).join('、')||short(plan.choices['角色'])||L('自由创作','Free scene'));
  go('home');await poll()
 }catch(e){message=e.message||L('请稍后重试','Please retry')}
 finally{dreamBusy=false;$('dream').disabled=false;dreamNote(message)}
}

function visionLabel(){
 const mode=prefs.vision||'off';
 $('visionMode').textContent=L('看图检查 · ','Review · ')+({auto:L('自动','Auto'),off:L('关','Off'),check:L('仅提示','Report'),repair:L('可补画一次','One retry')})[mode]
}
async function visionPanel(){
 const m=modal(L('猫猫看图','Local review'),'vision');
 const panel=el('div');m.append(panel);
 const status=await call('writer_status');if(!panel.isConnected)return;
 panel.className='reviewSettings';
 panel.append(el('p','',L('只检查「一句话画图」和「继续改」的新作品。图片留在本机。每次看图约需十几秒，检查全身时可能更久。','Reviews new Just draw and Refine results locally. Allow extra time for full-body framing.')));
 async function choose(mode){
  await call('vision_mode',mode);prefs.vision=mode;visionLabel();closeModal()
 }
 if(!status.vision){
  const note=el('p','',L('从 Hugging Face 和 GitHub 下载视觉组件。已有 2B 约需 668 MB，否则约需 2 GB。','Downloads from Hugging Face and GitHub. About 668 MB with 2B installed, otherwise about 2 GB.'));
  panel.append(note);
  const install=btn(panel,L('安装并开启检查','Install review'),async()=>{
   install.disabled=true;note.textContent=L('正在下载并核验，请稍候…','Downloading and verifying…');
   const res=await call('install_vision');
   if(res.error){note.textContent=res.error;install.disabled=false;return}
   if(panel.isConnected)await choose('check')
  },'primary');
 }else{
  panel.append(el('p','',L('可核对人数、脚部入镜和部分场景、动作与衣着。结果可能看错，不能确认具体角色身份。','Checks people, framing and selected visual details. It can make mistakes and cannot verify character identity.')));
  btn(panel,L('仅提示 · 保留原图','Report only'),()=>choose('check'),'primary');
  panel.append(el('p','',L('开启补画后，要求全身但复查发现被裁切时，会多画一张并保留两版。','Optional retry adds one render for suspected cropping in full-body shots. Both images are kept.')));
  btn(panel,L('允许补画一次','Allow one retry'),()=>choose('repair'),'pill')
 }
 btn(panel,L('关闭检查','Disable'),()=>choose('off'),'quiet')
}
function showVision(m,v){
 const box=el('div','visionCard');m.append(box);
 box.append(el('b','',L('猫猫观察 · 仅供参考','Local observations · Approximate')));
 box.append(el('p','',L('主体人数 ','People ')+v.people+L('   /   脚部入镜 ','   /   Feet visible ')+({yes:L('是','Yes'),no:L('否','No'),unclear:L('不确定','Unclear')})[v.feet]));
 for(const [label,key] of [[L('场景','Scene'),'setting'],[L('服装','Outfit'),'outfit'],[L('动作','Pose'),'action']]){
  box.append(el('p','',label+'  ·  '+v[key]))
 }
 if(v.left_obs||v.right_obs){
  box.append(el('p','',L('左侧观察','Left')+'  ·  '+(v.left_obs||'-')+'   /   '+L('右侧观察','Right')+'  ·  '+(v.right_obs||'-')))
 }
 if(v.observed_props)box.append(el('p','',L('道具','Props')+'  ·  '+v.observed_props))
 if(v.repair_patch?.summary)box.append(el('p','',L('闭环修正','Repair')+'  ·  '+v.repair_patch.summary))
 const labels={'人数可能不符':'Check subject count','脚部可能被裁切':'Feet may be cropped','全身构图待确认':'Check full-body framing','请核对挥手动作':'Check wave','请核对蓝色裙装':'Check dress color'};
 const problems=v.problems.map(p=>L(p,labels[p]||'Check setting'));
 box.append(el('b','',problems.join(' / ')||L('已检查项中未发现明显冲突','No obvious mismatch in checked fields')))
}
function visionReport(job){
 const m=modal(L('本次看图结果','Review results'));
 showVision(m,job.vision);
 for(const [name,label] of [[job.first,L('看原图','First')],[job.image,L('看结果','Result')]]){
  if(name&&files.some(f=>f[1]===name))btn(m,label,()=>{closeModal();go('home');selectArt(name)},'pill')
 }
}

async function buildDrawing(plan,status,prior,quality,chatOpts=null){
  const job=defaults();
  job.preset='我的原有预设';
  job.vision=status.vision?(prefs.vision||'off'):'off';
  job.mode=prior?.mode||quality;
  const {checks}=await call('setup',prefs.lang);
  if(prior?.upgrade){
    if(prior.upgrade.mode&&checks[prior.upgrade.mode])job.mode=prior.upgrade.mode;
    if(prior.upgrade.enhance)job.enhance=true;
    if(prior.upgrade.face&&checks['面部细化'])job.face=true;
    if(prior.upgrade.hand&&checks['手部修复'])job.hand=true;
  }
  if(!checks[job.mode])job.mode=checks['快速预览']?'快速预览':'精细插画';
  if(!checks[job.mode]||!checks['文本编码']||!checks['图像解码']){setupGuide();throw Error(L('请先安装生图模型','Install image models first'))}
  const mergedChoices=Object.assign({},plan.choices);
  if(chatOpts?.style&&!mergedChoices['画风']&&!(plan.layers&&plan.layers['画风']))mergedChoices['画风']=chatOpts.style;
  Object.assign(job,{text:plan.text,choices:mergedChoices,multi:!!plan.cast.length,interaction:plan.interaction,regional:plan.regional,negativeExtra:plan.negativeExtra,aspect:plan.aspect||chatOpts?.aspect||'',blueprint:plan.blueprint||null,rescaleCfg:chatOpts?.rescaleCfg!==false,cfgZeroStar:!!chatOpts?.cfgZeroStar});
  if(job.multi)job.cast=plan.cast;
  const localDb=(typeof db!=='undefined'&&db)?db:{};
  const stacked=[];
  if(chatOpts?.loras?.length){
    for(const item of chatOpts.loras){
      if(item?.name&&localDb.packs?.includes(item.name)&&localDb.packMeta?.[item.name]?.compatible!==false&&!stacked.some(x=>x.name===item.name)&&stacked.length<3)stacked.push(Object.assign({},item));
    }
  }
  if(!job.multi&&job.choices['角色']){
    const bind=localDb.bindings?.[localDb.catalog?.['角色']?.[job.choices['角色']]];
    if(bind&&localDb.packs?.includes(bind.lora)&&localDb.packMeta?.[bind.lora]?.compatible!==false&&!stacked.some(x=>x.name===bind.lora)&&stacked.length<3){
      stacked.push({name:bind.lora,strength:bind.strength,trigger:bind.trigger||'',kind:'角色'});
    }
  }
  if(stacked.length){
    job.loras=stacked;job.pack=stacked[0].name;job.strength=stacked[0].strength;job.trigger=stacked[0].trigger||'';
  }
  if(checks['面部细化']&&(job.multi||/\bfull[- ]body\b|wide shot|feet in frame/i.test(job.text)||plan.face)){
    job.face=true;
  }
  if(chatOpts?.autoHand&&checks['手部修复']){
    job.hand=true;
  }
  if(plan.enhance||(chatOpts?.enhance&&!prior?.upgrade)){
    job.enhance=true;
    if(checks['精细插画'])job.mode='精细插画';
  }
  job.seed=prior?.seed||String(crypto.getRandomValues(new Uint32Array(1))[0]);
  return job
}
