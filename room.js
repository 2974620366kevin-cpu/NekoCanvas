// The chat and the advanced editor share the queue, never the draft.
let threads=[],roomActive=null,roomSerial=0,roomStarted=false,roomQuality='快速预览';
let roomStyle='',roomLoras=[],roomRescale=true,roomCfgZero=false,roomAutoHand=false,roomAspect='',roomEnhance=false;
const roomJobs=new Map();
function saveChatPrefs(){
 if(!roomStarted)return;
 call('save_chat_prefs',{style:roomStyle,loras:roomLoras,rescaleCfg:roomRescale,cfgZeroStar:roomCfgZero,autoHand:roomAutoHand,
  quality:roomEnhance?'高清细化':roomQuality,aspect:roomAspect}).catch(()=>{});
}
function copyText(text,label='已复制'){
 const done=()=>toast(L(label,'Copied'));
 if(navigator.clipboard?.writeText){
  navigator.clipboard.writeText(String(text||'')).then(done).catch(()=>fallbackCopy(text,done));
 }else fallbackCopy(text,done);
}
function fallbackCopy(text,done){
 const ta=el('textarea');ta.value=String(text||'');ta.style.position='fixed';ta.style.opacity='0';
 document.body.append(ta);ta.select();try{document.execCommand('copy');done()}finally{ta.remove()}
}
const artist=`<svg class="painter" viewBox="0 0 320 155" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<ellipse cx="162" cy="139" rx="109" ry="8" fill="#dbbed9" opacity=".35"/>
<g fill="#ffbc65"><path d="M60 48Q63 63 74 64Q63 67 60 82Q57 67 45 64Q57 62 60 48M259 12Q261 23 270 24Q262 25 259 36Q257 25 249 24Q258 23 259 12"/><circle cx="83" cy="31" r="3"/><circle cx="270" cy="91" r="4"/></g>
<g fill="#e8889e"><path d="M82 86c-15-3-14-14-7-13 3 0 4 3 4 3 4-10 14-3 3 10M221 29c-14-5-10-14-4-10 6-6 12 0 4 10"/><circle cx="44" cy="102" r="3"/></g>
<g stroke="#563d55" stroke-width="3.3" stroke-linejoin="round" stroke-linecap="round">
<path d="M218 116c41 1 23-37 44-33 24 5 3 59-54 51" fill="#f9bb86"/>
<path d="M124 92Q103 101 99 126L226 127Q221 97 201 90" fill="#c7b7f4"/>
<path d="M103 60Q97 13 110 14Q117 13 136 32Q159 24 181 31Q212 2 216 23L216 60C244 130 76 132 103 60Z" fill="#fffaf1"/>
<path d="M106 58Q104 15 111 17L135 35Q135 52 106 58M182 34Q214 7 213 25L213 56Q194 55 182 34" fill="#f5ba85" stroke="none"/>
<path d="M113 43L112 26L125 38M199 37L209 26L209 44" fill="#ee9197" stroke="none"/>
<path d="M121 32Q112 12 149 10Q178 5 194 20L189 31Q152 24 121 32Z" fill="#ed86a4"/>
<path d="M154 9q-5-7 6-6l5 6M124 32Q155 21 190 31" fill="#ffcf93"/>
<g fill="#52394e"><ellipse cx="133" cy="68" rx="3.3" ry="5"/><ellipse cx="186" cy="68" rx="3.3" ry="5"/></g>
<path d="M151 78q4 7 9 0q5 7 9 0M158 73h4l-2 2zM100 78l-11-3M102 84l-10 3M216 77l11-4M215 84l11 3"/>
<g fill="#ffb3b9" stroke="none"><ellipse cx="122" cy="79" rx="9" ry="5"/><ellipse cx="197" cy="79" rx="9" ry="5"/></g>
<path d="M80 121l81-5 71 5 9 14-81 5-88-5z" fill="#b5a2e9"/>
<path d="M82 113q48-9 78 5 25-14 72-5l5 15q-46-8-77 8-33-15-85-7z" fill="#fffdf8"/>
<path d="M160 119v15M104 125l12 1M184 121l20-2" stroke="#dba8c5" stroke-width="2"/>
<path d="M113 107c-12 3-10 21 7 20 18-1 21-26-7-20M194 106c-17 4-12 22 5 20q19-3 11-17" fill="#fffaf1"/>
<g transform="rotate(32 217 91)"><path d="M212 65h10l-2 57-4 6-3-6z" fill="#e2a467"/><path d="M212 65v-9h10v9z" fill="#ffdc93"/><path d="M212 56q-10-10 4-33c0 13 20 19 6 33z" fill="#e983a7"/></g>
<path d="M208 107q7 3 2 13" stroke="#fffaf1" stroke-width="5"/>
</g></svg>`;
function simple(){
 if(editing)return toast(L('请先完成局部重绘','Finish the retouch first'));
 document.body.classList.remove('wide');document.body.classList.add('chatting');
 showRoom();$('wish').focus()
}
function expert(view='home'){
 document.body.classList.remove('chatting','wide');go(view);requestAnimationFrame(fit)
}
function persistRoom(){
 const rows=threads.filter(t=>t.turns.length).map(t=>({turns:t.turns.filter(r=>r.plan||r.reply).map(r=>({
  reply:r.reply,local:r.local,pending:r.pending,subject:r.subject,base:r.base,
  brief:r.brief,plan:r.plan,mode:r.mode,seed:r.seed,image:r.image,first:r.first,review:r.review,error:r.error
 }))})).filter(t=>t.turns.length);
 call('save_chats',rows,++roomSerial).catch(()=>toast(L('对话保存失败','Could not save conversation')))
}
function roomLanguage(){
 if($('roomRead'))$('roomRead').querySelector('span').textContent=L('图片反推','Image to prompt');
 if($('readLaunch'))$('readLaunch').lastChild.textContent=L('图片反推','Image to prompt');
 for(const [key,zh,en] of [['fresh','新对话','New chat'],['roomAlbum','我的图库','Gallery'],['roomStars','我的收藏','Favorites'],['roomSettings','设置与帮助','Settings']])$(key).querySelector('span').textContent=L(zh,en);
 $('simpleMode').lastChild.textContent=L('对话画室','Chat studio');$('expertMode').lastChild.textContent=L('高级模式','Advanced');
 $('findThread').placeholder=L('搜索对话','Search chats');$('findThread').setAttribute('aria-label',$('findThread').placeholder);
 $('pastLabel').textContent=L('最近对话','Recent chats');$('tipTitle').textContent=L('小猫贴士','Studio tip');
 $('tipBody').textContent=L('想换衣服或背景？画好后接着说就行。','Ask for a new outfit or background after drawing.');
 $('enterTip').textContent=L('Enter 发送　Shift + Enter 换行','Enter to send · Shift + Enter for a new line');
 updateStyleCapsule();showRoom()
}
function updateStyleCapsule(){
 const btnEl=$('styleCapsule');if(!btnEl)return;
 const parts=[];
 if(roomEnhance)parts.push(L('高清','HD'));
 else if(roomQuality==='精细插画')parts.push(L('精细','Fine'));
 if(roomAspect){const map={portrait:'2:3',landscape:'3:2',wide:'16:9',square:'1:1',tall:'9:16'};parts.push(map[roomAspect]||roomAspect)}
 if(roomStyle)parts.push(short(roomStyle).replace(/\s*\(@[^)]+\)/,''));
 if(roomLoras.length)parts.push('+'+roomLoras.length+' LoRA');
 btnEl.classList.toggle('active',parts.length>0);
 btnEl.querySelector('span').textContent=parts.length?parts.join(' · '):L('画风 / 增强','Style / LoRA');
 btnEl.title=L('绘图偏好','Drawing settings')+' · '+btnEl.querySelector('span').textContent;
}
function openChatStyle(){
 const m=modal(L('对话画室偏好与增强包','Chat studio & LoRAs'),'chatStyle');
 m.append(el('b','',L('画质与默认画幅','Quality & aspect')));
 const qChips=el('div','styleChips');m.append(qChips);
 for(const [label,q,enh] of [[L('快速预览','Quick'),'快速预览',false],[L('精细插画','Fine'),'精细插画',false],[L('高清细化','HD Refine'),'精细插画',true]]){
  const on=(roomEnhance===enh)&&(enh||roomQuality===q);
  btn(qChips,label,()=>{roomQuality=q;roomEnhance=enh;saveChatPrefs();updateStyleCapsule();openChatStyle()},on?'on':'');
 }
 const aChips=el('div','styleChips');m.append(aChips);
 for(const [id,label] of [['',L('自动画幅','Auto')],['portrait',L('竖图 2:3','2:3')],['landscape',L('横图 3:2','3:2')],['wide',L('宽屏 16:9','16:9')],['tall',L('竖屏 9:16','9:16')],['square',L('方图 1:1','1:1')]]){
  btn(aChips,label,()=>{roomAspect=id;saveChatPrefs();updateStyleCapsule();openChatStyle()},roomAspect===id?'on':'');
 }
 const vChips=el('div','styleChips');m.append(vChips);
 const curVision=prefs.vision||'off';
 for(const [id,label] of [['off',L('看图：关','Review: Off')],['check',L('看图：仅提示','Review: Report')],['repair',L('看图：自动修正','Review: Auto-fix')]]){
  btn(vChips,label,async()=>{
   if(id!=='off'&&!(await call('writer_status')).vision)return toast(L('请先在高级模式的「看图检查」中安装视觉组件。','Install visual review under Review in Advanced first.'));
   await call('vision_mode',id);prefs.vision=id;visionLabel();openChatStyle()
  },curVision===id?'on':'');
 }
 m.append(el('b','',L('轻画风（免下载即用）','Light styles (built-in)')));
 const chips=el('div','styleChips');m.append(chips);
 const styleKeys=['',...Object.keys(db.catalog['画风']||{}).filter(k=>k.startsWith('轻画风')||k.startsWith('轻增强')||['柔光日系插画','剧场版动画风','清爽动画赛璐珞','淡彩水彩'].includes(k))];
 for(const k of styleKeys){
  const label=k?short(k):L('默认','Default');
  btn(chips,label,()=>{roomStyle=k;saveChatPrefs();updateStyleCapsule();openChatStyle()},roomStyle===k?'on':'')
 }
 m.append(el('b','',L('本机增强包 / LoRA（最多叠加 3 层）','Local LoRAs (stack up to 3)')));
 const actionRow=el('div','bar');m.append(actionRow);
 btn(actionRow,L('国内直连在线库','Online library (CN)'),()=>{closeModal();openPacks()},'primary','box');
 btn(actionRow,L('导入文件（可多选）','Import files'),async()=>{const r=await call('tool','packs','');if(r.packs?.length){db=await call('init');for(const n of r.packs)if(roomLoras.length<3&&!roomLoras.some(x=>x.name===n)){const info=db.packMeta?.[n]||{};roomLoras.push({name:n,strength:info.strength||.65,trigger:info.keyword||'',kind:info.category||''})}saveChatPrefs();updateStyleCapsule();openChatStyle()}},'','folder');
 btn(actionRow,L('打开目录','Folder'),()=>call('lora_folder'),'quiet','folder');
 const installed=(db.packs||[]).filter(canUsePack);
 if(!installed.length)m.append(el('small','',L('暂无本机增强包，点上方在线库下载或导入文件。','No local LoRAs yet.')));
 const total=roomLoras.reduce((s,x)=>s+Number(x.strength||0),0);
 if(total>1.5)m.append(el('div','loraWarn',L('总权重 '+total.toFixed(2)+' 偏高，建议控制在 1.5 以内避免画面过拟合。','Total strength '+total.toFixed(2)+' > 1.5; consider lowering weights.')));
 roomLoras.forEach((item,idx)=>{
  const box=el('div','loraSlot');m.append(box);
  const head=el('div','bar');box.append(head);
  const metaInfo=db.packMeta?.[item.name]||{};
  head.append(el('b','',metaInfo.title||item.name),el('div','grow'));
  if(metaInfo.needs_clip)head.append(el('em','clipBadge','CLIP'));
  if(metaInfo.category)head.append(el('small','',metaInfo.category));
  btn(head,'',()=>{roomLoras.splice(idx,1);saveChatPrefs();updateStyleCapsule();openChatStyle()},'','x');
  const sl=el('input');sl.type='range';sl.min=0;sl.max=1.5;sl.step=.05;sl.value=item.strength;
  const val=el('b','',Number(item.strength).toFixed(2));
  const rowEl=el('div','formline');rowEl.append(el('span','',L('权重','Weight')),sl,val);box.append(rowEl);
  sl.oninput=()=>{item.strength=Number(sl.value);val.textContent=item.strength.toFixed(2);saveChatPrefs()};
  const trig=el('input');trig.placeholder=L('触发词（可留空）','Trigger word');trig.value=item.trigger||'';trig.oninput=()=>{item.trigger=trig.value.trim();saveChatPrefs()};box.append(trig);
  const sugg=metaInfo.suggested_triggers||[];
  if(sugg.length){const tr=el('div','triggerRow');box.append(tr);for(const w of sugg.slice(0,5))btn(tr,w,()=>{item.trigger=w;trig.value=w;saveChatPrefs()})}
 });
 if(installed.length&&roomLoras.length<3){
  const avail=installed.filter(n=>!roomLoras.some(x=>x.name===n));
  if(avail.length){
   const sel=chooseSelect([L('＋ 叠加一个本机增强包…','+ Add a local LoRA…'),...avail],'',v=>{
    if(!avail.includes(v))return;
    const info=db.packMeta?.[v]||{};
    roomLoras.push({name:v,strength:info.strength||.65,trigger:info.keyword||'',kind:info.category||''});
    saveChatPrefs();updateStyleCapsule();openChatStyle()
   });
   row(m,L('添加叠层','Add layer'),sel)
  }
 }
 m.append(el('b','',L('细节开关','Polish')));
 const rc=el('input');rc.type='checkbox';rc.checked=roomRescale;
 const cz=el('input');cz.type='checkbox';cz.checked=roomCfgZero;
 rc.onchange=()=>{roomRescale=rc.checked;if(rc.checked){roomCfgZero=false;cz.checked=false}saveChatPrefs()};
 cz.onchange=()=>{roomCfgZero=cz.checked;if(cz.checked){roomRescale=false;rc.checked=false}saveChatPrefs()};
 row(m,L('RescaleCFG 线条与高光优化（精细模式）','RescaleCFG line & highlight polish (Fine)'),rc);
 row(m,L('语义精准引导（CFG-Zero*）','Semantic alignment (CFG-Zero*)'),cz);
 const hc=el('input');hc.type='checkbox';hc.checked=roomAutoHand;hc.onchange=()=>{roomAutoHand=hc.checked;saveChatPrefs()};row(m,L('自动手部细化（需安装检测模型）','Auto hand refinement (experimental)'),hc);
 const bar=el('div','bar');m.append(bar);
 const defaultQuality=db.fine?'精细插画':'快速预览';
 if(roomStyle||roomLoras.length||roomAspect||roomEnhance||roomAutoHand||!roomRescale||roomCfgZero||roomQuality!==defaultQuality)
  btn(bar,L('恢复绘图默认值','Reset drawing settings'),()=>{roomStyle='';roomLoras=[];roomAspect='';roomEnhance=false;roomQuality=defaultQuality;roomRescale=true;roomCfgZero=false;roomAutoHand=false;saveChatPrefs();updateStyleCapsule();openChatStyle()},'quiet');
 bar.append(el('div','grow'));btn(bar,L('完成','Done'),()=>{saveChatPrefs();updateStyleCapsule();closeModal()},'primary')
}
async function initRoom(){
 threads=(await call('chat_history')).filter(t=>t.turns?.length);
 for(const t of threads)for(const r of t.turns)if(!r.image&&!r.error&&!r.reply)r.error=L('上次任务中断，请重新发送','Interrupted. Send again.');
 const savedChat=db.chatPrefs||{};
 roomQuality=savedChat.quality==='快速预览'?'快速预览':savedChat.quality==='精细插画'||savedChat.quality==='高清细化'||db.fine?'精细插画':'快速预览';
 roomEnhance=savedChat.quality==='高清细化';
 roomStyle=db.catalog?.['画风']?.[savedChat.style]?savedChat.style:'';
 roomAspect=savedChat.aspect||'';
 roomRescale=savedChat.rescaleCfg!==false;
 roomCfgZero=!!savedChat.cfgZeroStar;
 roomAutoHand=!!savedChat.autoHand;
 roomLoras=(savedChat.loras||[]).filter(x=>x?.name&&db.packs?.includes(x.name)&&canUsePack(x.name)).slice(0,3);
 roomStarted=true;newRoom();roomLanguage()
}
function newRoom(){
 $('findThread').value='';switchThread({turns:[]})
}
function switchThread(t){
 if(roomActive)roomActive.draft=$('wish').value;
 roomActive=t;$('wish').value=t.draft||'';showRoom();$('wish').focus()
}
function threadList(){
 const list=$('threads');list.replaceChildren();
 const search=$('findThread');search.hidden=!threads.length;
 const query=search.value.trim().toLowerCase();
 if(!threads.length)list.append(el('div','noChats',L('第一幅画，就从这里开始。','Your conversations will appear here.')));
 for(const t of threads){
  const match=t.turns.find(r=>r.brief.toLowerCase().includes(query));
  if(!match)continue;
  let item=el('div','thread'+(t===roomActive?' active':''));list.append(item);
  const title=match.brief;
  const entry=btn(item,'',()=>switchThread(t),'','chat');entry.title=title;entry.append(el('span','',title));
  const remove=btn(item,'',()=>ask(L('删除这段对话？','Delete this chat?'),L('图库里的图片会保留。','Images stay in your gallery.'),()=>{
   if(t.busy)return;threads=threads.filter(x=>x!==t);persistRoom();if(t===roomActive)newRoom();else threadList()
  }),'','trash');remove.disabled=!!t.busy;remove.title=L('删除对话','Delete chat')
 }
 if(!list.childElementCount)list.append(el('div','noChats',L('没找到相关对话','No matches')));
}
function populateStart(area){
 const hero=el('div','roomIntro');hero.innerHTML=artist;
 const title=el('h1','',L('今天，想画点什么','What shall we draw'));title.append(el('span','','?'));
 hero.append(title,el('p','',L('说说你想画的画面，画好后可以接着改。','Describe your idea. I’ll take it from there.')));
 const wrap=el('div','helloRoom');wrap.append(hero);area.append(wrap)
}
function contextTurn(t){return t.turns.findLast(r=>r.plan&&!r.error)}
function composeRoom(){
 const t=roomActive,prior=contextTurn(t),busy=!!t.busy;
 $('wish').placeholder=prior?L('接着说，你想改哪里？','What would you like to change?'):L('描述你想画的角色、动作或场景…','Describe a character, action or scene…');
 $('paintNow').disabled=busy;$('paintNow').querySelector('span').textContent=busy?L('绘制中','Working'):prior?L('接着画','Revise'):L('画一张','Draw');
}
function liveImage(name){return name&&files.some(f=>f[1]===name)}
function showRoom(scroll=true){
 if(!roomStarted)return;
 $('room').classList.toggle('emptyChat',!roomActive.turns.length);
 threadList();composeRoom();
 const area=$('letters'),offset=area.scrollTop;release(area);
 if(!roomActive.turns.length)return populateStart(area);
 const versions=[];
 for(const r of roomActive.turns){
  const group=el('div','turn');area.append(group);
  group.append(el('div','request',r.brief));
  const row=el('div','reply'),avatar=el('div','kit'),content=el('div','turnContent');
  avatar.innerHTML='<svg viewBox="0 0 64 64"><use href="#cat"/></svg>';row.append(avatar,content);group.append(row);
  const status=el('div','response'+(r.progress&&!r.error?' working':''));content.append(status);r.node=status;
  if(r.reply){status.textContent=r.reply;continue}
  if(r.progress&&!r.error){
   const progWrap=el('div','turnProgRow');
   const bar=el('div','turnProgress'),fill=el('div','turnProgressFill');
   fill.style.width=(r.step||0)+'%';bar.append(fill);r.barEl=fill;
   progWrap.append(bar);
   if(r.jobId)btn(progWrap,L('取消','Cancel'),()=>call('control',r.jobId,'stop'),'quiet','x');
   content.append(progWrap);
  }
  status.textContent=r.error||r.progress||(liveImage(r.image)?L('画好啦，看看这张。','Here’s your illustration.'):L('图片已从图库移除','Image no longer in the gallery'));
  if(r.error){btn(content,L('重新填入','Edit and retry'),()=>{$('wish').value=r.brief;$('wish').focus()},'pill');continue}
  const parent=versions[r.base];
  if(r.image){
   versions.push(r);
   const n=versions.length;
   status.textContent=L('第 '+n+' 张','Image '+n)+(parent?L(' · 基于第 '+(r.base+1)+' 张',' · From image '+(r.base+1)):'')+(r.local?L(' · 局部修改',' · Local edit'):parent?L(' · 整图重绘',' · Redraw'):'')+(liveImage(r.image)?'':' · '+status.textContent)
  }
  if(liveImage(r.image)){
   if(r.review?.retained)content.append(el('small','',L('补画未确认改善，继续使用原图。补画可在图库查看。','Kept the original. The retry is available in the gallery.')));
   const frames=el('div','outputs');content.append(frames);
   for(const name of [r.first,r.image].filter(liveImage)){
    const pic=btn(frames,'',()=>inspectRoom(name),'creation');thumb(pic,name,960);
    if(r.first)pic.append(el('small','',name===r.first?L('原图','Original'):L('补画','Retry')))
   }
   const buttons=el('div','roomActions');content.append(buttons);
   btn(buttons,L('收藏','Favorite'),async()=>{await favorite(r.image);showRoom(false)},favs.includes(r.image)?'liked':'','heart');
   btn(buttons,L('提示词','Prompts'),()=>roomPrompt(r),'','info');
   btn(buttons,L('反推','Describe'),()=>pictureLab('anima',r.image),'','wand');
   btn(buttons,L('原图编辑','Edit image'),()=>pictureLab('moss_edit',r.image),'','photos');
   const preceding=liveImage(parent?.image)?parent:r.base!=null?null:roomActive.turns.slice(0,roomActive.turns.indexOf(r)).findLast(x=>liveImage(x.image));
   if(preceding)btn(buttons,L('前后对比','Compare'),()=>compareTurns(preceding,r),'','compare');
   btn(buttons,L('再画一张','Another version'),()=>sendWish(false,r),'','reset').disabled=!!roomActive.busy;
   btn(buttons,L('高清精修','HD Refine'),()=>sendWish(false,null,{again:r,prior:r,upgrade:{mode:'精细插画',enhance:true,face:true,keepSeed:true}}),'','spark').disabled=!!roomActive.busy;
   if(r.local)btn(buttons,L('整图追改','Redraw full'),()=>sendWish(false,null,{text:L('沿用修改重绘整张','Redraw with changes'),again:r,prior:r,keepSeed:true}),'','wand').disabled=!!roomActive.busy;
   btn(buttons,L('用作参考','Use as ref'),async()=>{expert();await setRef(r.image)},'','photos');
   btn(buttons,L('高级精修','Advanced'),async()=>{expert();await selectArt(r.image);if(current===r.image)restore()},'','sliders');
   if(r.review)btn(buttons,L('看报告','Report'),()=>visionReport({vision:r.review,image:r.image,first:r.first}),'','eye')
  }
 }
 area.scrollTop=scroll?area.scrollHeight:offset
}
function inspectRoom(name){
 const m=modal(L('查看作品','Artwork'),'roomImage');let pic=el('div','roomPreview');m.append(pic);thumb(pic,name,2048);
 btn(m,L('在画布打开','Open in canvas'),()=>{closeModal();expert();selectArt(name)},'primary','canvas')
}
let roomRevision=-1;
function syncRoom(){
 if(!roomStarted)return;
 let refresh=false;
 for(const [id,entry] of roomJobs){
  const {t,r}=entry;
  const done=jobs.recent?.find(j=>j.id===id);
  const live=jobs.current?.id===id?jobs.current:jobs.pending?.find(j=>j.id===id);
  const j=done||live;if(!j)continue;
  if(j.image&&j.seed!=null)r.seed=String(j.seed);
  if(j.image&&j.image!==r.image){if(r.image)r.first=r.image;r.image=j.image;refresh=true;persistRoom()}
  r.progress=done?'':j.message;
  r.step=done?100:(j.step||0);
  if(r.barEl)r.barEl.style.width=r.step+'%';
  if(done){
   r.error=j.error?j.message:!j.image?L('任务已取消','Cancelled'):'';
   r.review=j.vision;r.first=j.first||r.first;t.busy=false;r.jobId=null;r.barEl=null;
   roomJobs.delete(id);persistRoom();refresh=true
  }else if(r.node&&r.node.textContent!==r.progress)r.node.textContent=r.progress
 }
 if(revision!==roomRevision){
  roomRevision=revision;
  if(roomActive.turns.some(r=>r.image))refresh=true
 }
 if(refresh)showRoom()
}
function compareTurns(a,b){
 const m=modal(L('前后对比','Compare versions'),'roomCompare');
 let mode='wipe';
 const switcher=el('div','channelTabs');m.append(switcher);
 const body=el('div');m.append(body);
 function draw(){
  switcher.replaceChildren();body.replaceChildren();
  btn(switcher,L('滑动卷帘','Slider wipe'),()=>{mode='wipe';draw()},mode==='wipe'?'on':'');
  btn(switcher,L('并排对比','Side by side'),()=>{mode='grid';draw()},mode==='grid'?'on':'');
  if(mode==='grid'){
   const grid=el('div','compareTurns');body.append(grid);
   for(const r of [a,b]){
    const item=el('div'),picture=btn(item,'',()=>inspectRoom(r.image));thumb(picture,r.image,1280);
    item.append(el('p','',r.brief));grid.append(item);
   }
  }else{
   const wrap=el('div','wipeCompare');body.append(wrap);
   const imgB=el('img');imgB.className='wipeBase';imgB.alt='';wrap.append(imgB);
   const clip=el('div','wipeOverlay');wrap.append(clip);
   const imgA=el('img');imgA.alt='';clip.append(imgA);
   const line=el('div','wipeLine');wrap.append(line);
   const tagA=el('span','wipeTag left',L('改前','Before')),tagB=el('span','wipeTag right',L('改后','After'));
   wrap.append(tagA,tagB);
   const setPct=p=>{p=Math.max(0,Math.min(100,p));clip.style.clipPath='inset(0 '+(100-p)+'% 0 0)';line.style.left=p+'%'};
   setPct(50);
   call('image',a.image,1600).then(s=>{if(imgA.isConnected)imgA.src=s});
   call('image',b.image,1600).then(s=>{if(imgB.isConnected)imgB.src=s});
   let dragging=false;
   wrap.onpointerdown=e=>{dragging=true;wrap.setPointerCapture(e.pointerId);const rect=wrap.getBoundingClientRect();setPct((e.clientX-rect.left)*100/rect.width)};
   wrap.onpointermove=e=>{if(!dragging)return;const rect=wrap.getBoundingClientRect();setPct((e.clientX-rect.left)*100/rect.width)};
   wrap.onlostpointercapture=()=>dragging=false;
   body.append(el('small','',L('左右拖动竖线对比差异 · 左侧：','Drag divider · Left: ')+a.brief+L('  /  右侧：',' / Right: ')+b.brief));
  }
 }
 draw();
}
function readTurn(t,brief){
 const history=t.turns.filter(r=>r.plan&&!r.error);
 const last=t.turns.at(-1);
 let prior=history.at(-1),text=brief.trim();
 if(/^(?:先|这次)?(?:算了|不画了|别画了|不用改了|不改了|取消|取消修改|先不画|先不改|never mind|cancel)[吧啦。！! ]*$/i.test(text))
  return {reply:L('好，先不改。','Okay, no changes.')};
 if(/^(?:请|帮我)?(?:开启看图自动修正|开启智能校验|开启自动补画|开启闭环修正)[吧啊。！! ]*$/.test(text))
  return {visionMode:'repair',reply:L('已开启 Qwen 智能看图与自动修正。接下来画图后会自动检查并修正偏差。','Enabled local Qwen visual check and auto-repair.')};
 if(/^(?:请|帮我)?(?:开启看图检查|开启看图提示)[吧啊。！! ]*$/.test(text))
  return {visionMode:'check',reply:L('已开启 Qwen 看图检查（仅提示）。','Enabled local Qwen visual review (report only).')};
 if(/^(?:请|帮我)?(?:关闭看图检查|关闭智能校验|关闭自动修正)[吧啊。！! ]*$/.test(text))
  return {visionMode:'off',reply:L('已关闭看图检查。','Disabled visual review.')};
 const fresh=text.match(/^(?:重新开始|换个主题|另画一张|从头开始|新主题|start over|new subject)[，,。:： ]*/i);
 if(fresh){
  text=text.slice(fresh[0].length).trim();
  return text?{text,base:-1}:{reply:L('好，这次想画什么？','What should I draw from scratch?'),base:-1}
 }
 const which=text.match(/^(?:请|还是|回到|用|按|基于|照着|在|从|改|我要|再用|以|帮我|把|切回|选择|选)*(最初|原来|上上一?|上一?|第\d+|第(?:[一二三四五六七八九]?十[一二三四五六七八九]?|[一二三四五六七八九]))(?:的)?(?:张|幅|版|次)(?:图|画)?(?:的基础上|为基础|为准)?[，,。 ]*/);
 if(which&&!/^上(?:一)?(?:张|版|次)(?:图)?(?:不对|错了|画错了|还是|没)/.test(text)){
  const key=which[1];
  const num=key.slice(1),digits='零一二三四五六七八九';
  const [tens,ones]=num.split('十');
  const cn=ones===undefined?digits.indexOf(num):(tens?digits.indexOf(tens):1)*10+(ones?digits.indexOf(ones):0);
  const index=['上','上一'].includes(key)?Math.max(0,history.length-2):['上上','上上一'].includes(key)?history.length-3:
   /^第\d/.test(key)?Number(key.slice(1))-1:key.startsWith('第')?cn-1:0;
  prior=history[index];
  if(!prior)return {reply:L('没找到那一版，想从第几张开始改？','Which image should I use?')};
  text=text.slice(which[0].length).trim();
  if(/^(?:改|修改|接着改|继续改)?[吧。！! ]*$/.test(text))return {prior,reply:L('想在这一版上改哪里？','What should change in that version?'),base:index}
 }else if(last?.reply&&last.base!=null){
  prior=history[last.base]
 }
 const base=history.indexOf(prior);
 if(!which&&last?.pending){
  const slot=text.match(/^(?:是|改|就|要|让)?(左边|右边|左侧|右侧|中间|中央|正中|两个人|他们|她们|两个|两人|三个人|三人|大家)(?:的)?(?:那个|那个人|的人|人|女孩|男孩|都)?[。！! ]*$/);
  const who=prior?.plan?.cast?.filter(([role])=>{
   const label=role.split(' · ').at(-1),name=text.replace(/[。！! ]+$/,'');
   return label===name||(role.startsWith('邦邦 · ')&&label.length===4&&label.slice(-2)===name)
  })||[];
  if(slot||who.length===1){
   const target=slot?(text.includes('左')?'左边':text.includes('右')?'右边':text.includes('中')?'中间':prior?.plan?.cast?.length===3?'三人都':'两人都'):who[0][0].split(' · ').at(-1);
   const pronoun=last.pending.match(/^(?:然后|接着|再|请|帮我|这次|就|我想|能不能)*(只)?(?:让|给|把)?[她他](?!们)(?:的)?/);
   text=(pronoun?.[1]?'只让':'')+target+last.pending.slice(pronoun?.[0].length||0)
  }
 }
 if(prior&&/^(?:请|再|帮我|给我)*(?:重新画一张|重新画|重画一张|重画|再画一张|换一张|再来一张|重来|再试一次|try again)[吧啊。！! ]*$/i.test(text))
  return {again:prior,prior};
 if(prior&&/^(?:请|帮我|把这张|这张|再)*(?:高清细化|高清重画|高清化|精修一下|精修这张|画得更精细|更精细一点|提高画质|放大细化|高清版|细化一下)[吧啊。！! ]*$/.test(text))
  return {again:prior,prior,upgrade:{mode:'精细插画',enhance:true,face:true,keepSeed:true}};
 if(prior&&/^(?:请|帮我|把这张|这张|再)*(?:修一下脸|把脸修精致|脸部细化|面部细化|五官细化)[吧啊。！! ]*$/.test(text))
  return {again:prior,prior,upgrade:{face:true,keepSeed:true}};
 if(prior&&/^(?:请|帮我|把这张|这张|再)*(?:修一下手|把手指修好|手部细化|手指细化|修手)[吧啊。！! ]*$/.test(text))
  return {again:prior,prior,upgrade:{hand:true,keepSeed:true}};
 if(/^(?:请|帮我)?(?:关闭增强包|不用增强包|清除增强包|卸掉增强包|关闭\s*lora)[吧啊。！! ]*$/i.test(text))
  return {clearLoras:true,reply:L('已关闭当前对话叠加的增强包。','Cleared active LoRAs for chat.')};
 if(/^(?:请|帮我)?(?:关闭画风|恢复默认画风|清空画风|不用画风)[吧啊。！! ]*$/.test(text))
  return {setStyle:'',reply:L('已恢复默认画风。','Reset chat style to default.')};
 // A request for a different composition needs fresh noise, even with the same brief.
 if(prior&&/^(?:(?:这张|手指|手|姿势|动作|构图|互动|感觉|还是|依然)*(?:不对|没改对|不自然|没变化|没有变化|不行)[，,。 ]*)?(?:请|帮我|保留描述[，, ]*|保持描述不变[，, ]*)*(?:换个构图|换一种构图|换个种子|换种构图|换个随机种子)(?:重新画|再画一张|再试一次|重画|再试试|再来一张)?[吧啊。！! ]*$/.test(text))
  return {again:prior,prior};
 const complaint=/^(?:(?:这|那|上)一?(?:版|次|张)(?:图)?|感觉|还是|好像|画得|画的|画|完全|有点|都|很|不太|太|并没有|又|你|这个|双人|两个人|她们|他们|两人)*(?:(动作|表情|背景|场景|服装|衣服|人物|互动|姿势|颜色|光线|氛围|画风|风格|角度|视角|构图|画面|效果)(?:画得|画的|还是|完全|都|有点)?)?(?:不对|不准确|画错了|错了|反了|不太对|不好看|不满意|没画对|没改|没有变化|没有互动|没互动|各干各的|各看各的|手没碰到|手没有碰到|不自然|不协调|不行|不合适|很差|太差了|太怪了|不喜欢)(?:了|啊|呀|吧|呢|嘛|啦|！|!|\s)*(?:[，,。；;：:]\s*|$)/;
 const feedback=text.match(complaint);
 if(feedback){
  text=text.slice(feedback[0].length).trim();
  if(!text){
   const part=feedback[1];
   return {base,subject:part,reply:prior?L(part?'你希望'+part+'改成什么样？其他部分我会沿用。':'具体想改哪里？接着说就好，不用重输整段描述。','What should change? You can keep the rest of the description.'):L('你希望画面是什么样的？','What would you like to draw?')}
  }
 }
 if(/^(?:我想要的|我要的|我说的)?不是.+[，,]?(?:而是|应该是)/.test(text)){
  if(prior?.plan?.cast?.length===2&&/各自|各看各|各干各|碰到|两把伞|两本书|一人一|合十|击掌|牵手|撑伞/.test(text)){
   text=text.split(/而是|应该是/).at(-1).trim()
  }else text=text.replace(/^(?:我想要的|我要的|我说的)?不是(.+?)[，,]?(?:而是|应该是)(.+)$/,'把$1换成$2')
 }
 const subject=feedback?.[1]||(!which&&last?.subject);
 if(subject&&!text.startsWith('把')&&/^(背景|场景|动作|衣服|服装|表情|姿势|构图|画风|风格|光线|氛围|角度|视角|颜色)$/.test(subject)&&!text.includes(subject)){
  text=subject+'换成'+text.replace(/^(?:应该是|应该|我要的是|我想要|我要|请|换成|改成|改为|要|是)+/,'')
 }
 return {text,prior,base}
}
async function ensureEditTools(edit,upgrade,t,r){
 const face=!!edit||upgrade?.face&&!upgrade.enhance;
 const hand=['palms','hand'].includes(edit?.kind)||upgrade?.hand;
 if(!face&&!hand)return true;
 const {checks}=await call('setup',prefs.lang);
 if((!face||checks['面部细化'])&&(!hand||checks['手部修复']))return true;
 if(t!==roomActive||$('dialog').open)throw Error(L('请回到这段对话重新发送，以安装定位组件。','Return to this chat and send again to install the detectors.'));
 const ok=await new Promise(resolve=>{
  ask(L('安装局部修改组件？','Install local editing tools?'),
   L('首次需下载约 24 MB 的面部和手部检测模型，另按需安装 ONNX Runtime。图片保留在本机，安装后会继续这次修改。',
     'Downloads about 24 MB of face and hand detectors and installs ONNX Runtime if needed. Images stay on this device. This edit will resume automatically.'),
   ()=>resolve(true));
  $('dialog').addEventListener('close',()=>resolve(false),{once:true});
 });
 if(!ok)return false;
 r.progress=L('正在安装局部修改组件…','Installing local editing tools…');
 if(t===roomActive)showRoom();
 const result=await call('install_detectors');
 if(!result.ready)throw Error(result.error||L('安装未完成，原图未改。','Setup incomplete. The original is unchanged.'));
 return true;
}
async function sendWish(install=false,again=null,forcedIntent=null){
 const t=roomActive,brief=forcedIntent?.upgrade?L('高清精修','HD Refine'):again?L('再画一张','Another version'):(forcedIntent?.text||$('wish').value.trim());
 if(!brief){$('wish').focus();return toast(L('先写下想画的内容吧','Describe your idea first'))}
 if(t.busy)return;
 if(!threads.includes(t)&&threads.length>=60)return toast(L('已保存 60 段对话，请先移除不需要的记录','Remove an old chat first (60 saved)'));
 const intent=forcedIntent||(again?{prior:contextTurn(t)}:readTurn(t,brief));
 const {prior}=intent,quality=roomQuality;
 if(intent.reply){
  let {reply,base,subject,visionMode,clearLoras,setStyle}=intent;
  if(clearLoras){roomLoras=[];saveChatPrefs();updateStyleCapsule()}
  if(setStyle!==undefined){roomStyle=setStyle;saveChatPrefs();updateStyleCapsule()}
  if(visionMode){
   const status=await call('writer_status');
   if(visionMode!=='off'&&!status.vision){
    reply=L('请先在高级模式点「看图检查」安装 Qwen 视觉组件。','Please install the Qwen vision component under Review in Advanced mode first.');
   }else{
    await call('vision_mode',visionMode);prefs.vision=visionMode;visionLabel();
   }
  }
  t.turns.push({brief,reply,base,subject});threads=[t,...threads.filter(x=>x!==t)];
  t.draft='';$('wish').value='';showRoom();persistRoom();$('wish').focus();return
 }
 const variation=again||intent.again;
 t.busy=true;composeRoom();threadList();
 let r;
 try{
  const status=await call('writer_status');
  if(!variation&&!status.ready.length&&!install){
   return ask(L('安装本地画室助手？','Install local assistant?'),L('首次使用需下载约 561 MB，安装后自动画一张。','Download about 561 MB, then draw one image.'),()=>{if(t===roomActive&&brief===$('wish').value.trim())sendWish(true)})
  }
  r={brief,progress:intent.upgrade?.hand?L('正在细化手部…','Refining hands…'):intent.upgrade?L(intent.upgrade.enhance?'正在高清精修…':'正在细化面部…',intent.upgrade.enhance?'Refining in high resolution…':'Refining face…'):again?L('正在准备新版本…','Preparing a variation…'):L('正在理解你的描述…','Planning your picture…')};
  t.turns.push(r);threads=[t,...threads.filter(x=>x!==t)];
  if(!again&&t.draft?.trim()===brief)t.draft='';
  if(t===roomActive){if(!again&&$('wish').value.trim()===brief)$('wish').value='';showRoom()}else threadList()
  if(!variation&&!status.ready.length){
   r.progress=L('正在安装本地助手…','Installing assistant…');if(t===roomActive)showRoom();
   const res=await call('writer_run','0.8','',true);if(res.error)throw Error(res.error)
  }
  const {localEdit,...plan}=variation?.plan||await call('imagine',intent.text,prior?.plan||null,prior?.image||'');
  if(plan.error?.includes('左边还是右边')||plan.error?.includes('左边、中间还是右边')){
   const reply=prior?.plan?.cast?.length===3?L('想改左边、中间还是右边？也可以说角色名。','Left, center or right? You can also name the character.'):plan.localOnly?L('想改左边还是右边？','Which person, left or right?'):L('想改左边、右边，还是两个人都改？','Left, right, or both?');
   Object.assign(r,{reply,pending:intent.text,base:intent.base,progress:''});
   t.busy=false;persistRoom();return
  }
  if(plan.error||plan.missing)throw Error(plan.error||L('需要先安装助手','Install the assistant first'));
  if(!await ensureEditTools(localEdit,intent.upgrade,t,r)){
   Object.assign(r,{reply:L('已取消安装，原图未改。','Setup cancelled. The original is unchanged.'),base:intent.base,progress:''});
   t.busy=false;persistRoom();return
  }
  const priorCtx=intent.upgrade?{seed:prior.seed,mode:intent.upgrade.mode||quality,upgrade:intent.upgrade}:((!variation||intent.keepSeed)&&prior?{seed:prior.seed,mode:quality}:null);
  const job=await buildDrawing(plan,status,priorCtx,quality,{style:roomStyle,loras:roomLoras,rescaleCfg:roomRescale,cfgZeroStar:roomCfgZero,autoHand:roomAutoHand,aspect:roomAspect,enhance:roomEnhance});
  if(localEdit){job.localEdit=localEdit;job.vision='off';job.count=1}
  const result=await call('submit',job);
  if(result.error)throw Error(result.error);
  const base=t.turns.filter(x=>x.plan&&!x.error).indexOf(variation||prior);
  Object.assign(r,{base,plan,local:!!localEdit,mode:job.mode,seed:job.seed,jobId:result.id,step:0,progress:L('已加入队列','Queued')});
  roomJobs.set(result.id,{t,r});persistRoom();poll()
 }catch(err){
  if(r)r.error=err.message;else toast(err.message)
 }finally{
  if(!r||r.error)t.busy=false;
  if(t===roomActive)showRoom();else threadList()
 }
}
$('wish').addEventListener('keydown',e=>{
 if(e.key==='Enter'&&!e.isComposing&&!e.shiftKey){e.preventDefault();sendWish()}
});

async function roomPrompt(turn){
 const data=await call('info',turn.image);
 const recipe=data.recipe||{};
 const s=recipe.settings||{};
 const m=modal(L('这张图的提示词','Image prompts'));
 const tags=[turn.mode,s.preset,s.aspect,s.enhance?L('高清细化','Hires refine'):'',s.face?L('面部细化','Face refine'):''].filter(Boolean);
 m.append(el('b','',tags.join(' · ')));
 const sections=recipe.positive?[[L('正向','Positive'),recipe.positive],[L('负向','Negative'),recipe.negative]]:
  [[L('旧作品仅保留原始描述','Original description only'),recipe.prompt||turn.plan.text]];
 if(!recipe.localEdit&&recipe.blueprint?.anchor){
  sections.push([L('Qwen 结构锚点（前期步数）','Qwen structure anchor (early steps)'),recipe.blueprint.anchor]);
 }
 if(!recipe.localEdit&&s.regional&&recipe.blueprint?.region_prompts?.length){
  sections.push([L('Qwen 分区条件（从左到右）','Qwen regional prompts (left to right)'),recipe.blueprint.region_prompts.join('\n')]);
 }
 for(const [label,content] of sections){
  const head=el('div','bar');head.append(el('p','',label),el('div','grow'));
  btn(head,L('复制','Copy'),()=>copyText(content,'已复制提示词'),'quiet');
  m.append(head);
  const field=el('textarea','writerEnglish');field.readOnly=true;field.value=content||'';m.append(field)
 }
}
