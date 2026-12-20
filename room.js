// The chat and the advanced editor share the queue, never the draft.
let threads=[],roomActive=null,roomSerial=0,roomStarted=false,roomQuality='快速预览';
const roomJobs=new Map();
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
 const rows=threads.filter(t=>t.turns.length).map(t=>({turns:t.turns.filter(r=>r.plan).map(r=>({
  brief:r.brief,plan:r.plan,mode:r.mode,seed:r.seed,image:r.image,first:r.first,review:r.review,error:r.error
 }))})).filter(t=>t.turns.length);
 call('save_chats',rows,++roomSerial).catch(()=>toast(L('对话保存失败','Could not save conversation')))
}
function roomLanguage(){
 for(const [key,zh,en] of [['fresh','新对话','New chat'],['roomAlbum','我的图库','Gallery'],['roomStars','我的收藏','Favorites'],['roomSettings','设置与帮助','Settings']])$(key).querySelector('span').textContent=L(zh,en);
 $('simpleMode').lastChild.textContent=L('对话画室','Chat studio');$('expertMode').lastChild.textContent=L('高级模式','Advanced');
 $('pastLabel').textContent=L('最近对话','Recent chats');$('tipTitle').textContent=L('小猫贴士','Studio tip');
 $('tipBody').textContent=L('想换衣服或背景？画好后接着说就行。','Ask for a new outfit or background after drawing.');
 $('enterTip').textContent=L('Enter 发送','Enter to send');
 showRoom()
}
async function initRoom(){
 threads=(await call('chat_history')).filter(t=>t.turns?.length);
 for(const t of threads)for(const r of t.turns)if(!r.image&&!r.error)r.error=L('上次任务中断，请重新发送','Interrupted. Send again.');
 roomQuality=db.fine?'精细插画':'快速预览';
 roomStarted=true;newRoom();roomLanguage()
}
function newRoom(){
 switchThread({turns:[]})
}
function switchThread(t){
 if(roomActive)roomActive.draft=$('wish').value;
 roomActive=t;$('wish').value=t.draft||'';showRoom();$('wish').focus()
}
function threadList(){
 const list=$('threads');list.replaceChildren();
 if(!threads.length)list.append(el('div','noChats',L('第一幅画，就从这里开始。','Your conversations will appear here.')));
 for(const t of threads){
  let item=el('div','thread'+(t===roomActive?' active':''));list.append(item);
  const title=t.turns[0].brief;
  const entry=btn(item,'',()=>switchThread(t),'','chat');entry.title=title;entry.append(el('span','',title));
  const remove=btn(item,'',()=>ask(L('删除这段对话？','Delete this chat?'),L('图库里的图片会保留。','Images stay in your gallery.'),()=>{
   if(t.busy)return;threads=threads.filter(x=>x!==t);persistRoom();if(t===roomActive)newRoom();else threadList()
  }),'','trash');remove.disabled=!!t.busy;remove.title=L('删除对话','Delete chat')
 }
}
function populateStart(area){
 const hero=el('div','roomIntro');hero.innerHTML=artist;
 const title=el('h1','',L('今天，想画点什么','What shall we draw'));title.append(el('span','','?'));
 hero.append(title,el('p','',L('告诉我你脑海里的画面，剩下的交给小猫。','Describe your idea. I’ll take it from there.')));
 const picks=el('div','ideaList');
 for(const [slot,zh,en,example,eng] of [
 ['idea0','窗边的少女','Window light','画一张丰川祥子坐在窗边看书的插画，午后阳光穿过树叶洒在她的蓝色长发上，柔和的半身近景。','Togawa Sakiko reading by a window, sunlight falling through leaves on her blue hair, soft upper-body portrait.'],
 ['idea1','紫藤花开','Wisteria','千早爱音穿着浅蓝色振袖和服在紫藤庭院里回眸微笑，花瓣随风飘落，全身照。','Chihaya Anon in a light blue kimono, looking back and smiling in a wisteria garden, falling petals, full body.'],
 ['idea2','雨天散步','After rain','祥子和爱音在雨后的街道并肩散步，共撑一把透明的伞，街灯倒映在水面，正面全身。','Togawa Sakiko and Chihaya Anon walking together under a shared clear umbrella, reflections after rain, full body.']
 ]){
  const card=btn(picks,'',()=>{$('wish').value=L(example,eng);$('wish').focus()},'idea');
  const frame=el('div','ideaFrame');card.append(frame);sampleImage(frame,slot);
  card.append(el('b','',L(zh,en)),el('span','','↗'))
 }
 const wrap=el('div','helloRoom');wrap.append(hero,picks);area.append(wrap)
}
function chatQuality(){
 const m=modal(L('选择画质','Image quality'));
 m.append(el('p','',L('对话默认使用完整正负预设。精细插画使用 32 步，较慢。快速预览使用 10 步，适合先试构图。','Chat uses the full preset. Fine uses 32 steps. Quick uses 10 for a faster sketch.')));
 for(const name of ['快速预览','精细插画']){
  const b=btn(m,L(name,name==='快速预览'?'Quick':'Fine'),()=>{roomQuality=name;closeModal();composeRoom()},roomQuality===name?'primary':'pill');
  b.disabled=name==='精细插画'&&!db.fine
 }
}
function contextTurn(t){return t.turns.findLast(r=>r.plan&&!r.error)}
function composeRoom(){
 const t=roomActive,prior=contextTurn(t),busy=!!t.busy;
 $('wish').placeholder=prior?L('想改哪里？比如「把蓝色换成白色」','What would you like to change?'):L('描述你想画的角色、动作或场景…','Describe a character, action or scene…');
 $('paintNow').disabled=busy;$('paintNow').querySelector('span').textContent=busy?L('绘制中','Working'):prior?L('接着画','Revise'):L('画一张','Draw');
 $('renderMode').innerHTML=icon('sliders');$('renderMode').append(L(roomQuality,roomQuality==='快速预览'?'Quick':'Fine'));
 $('duetPicker').innerHTML=icon('people');$('duetPicker').append(L('双人互动','Duet'));
 $('checkArt').innerHTML=icon('eye');$('checkArt').append(L('看图检查','Review'));
 const line=$('contextLine');line.replaceChildren();line.hidden=!prior;
 if(prior){line.append(el('span','',prior.plan.duet?L('指出互动问题可换动作方案补画','Report a missed gesture for a new take'):L('沿用上一张的种子重新绘制','Redrawing with the previous seed')));btn(line,L('换个主题','New subject'),()=>{const text=$('wish').value;newRoom();$('wish').value=text},'quiet')}
}
function liveImage(name){return name&&files.some(f=>f[1]===name)}
function showRoom(scroll=true){
 if(!roomStarted)return;
 threadList();composeRoom();
 const area=$('letters'),offset=area.scrollTop;release(area);
 if(!roomActive.turns.length)return populateStart(area);
 for(const r of roomActive.turns){
  const group=el('div','turn');area.append(group);
  group.append(el('div','request',r.brief));
  const row=el('div','reply'),avatar=el('div','kit'),content=el('div','turnContent');
  avatar.innerHTML='<svg viewBox="0 0 64 64"><use href="#cat"/></svg>';row.append(avatar,content);group.append(row);
  const status=el('div','response'+(r.progress&&!r.error?' working':''));content.append(status);r.node=status;
  status.textContent=r.error||r.progress||(liveImage(r.image)?L('画好啦，看看这张。','Here’s your illustration.'):L('图片已从图库移除','Image no longer in the gallery'));
  if(r.plan?.duet&&r.plan.feedback&&liveImage(r.image)&&!r.error&&!r.progress)status.textContent=L('已按反馈补画 · 保留了上一版','Revised · Original kept');
  if(r.error){btn(content,L('重新填入','Edit and retry'),()=>{$('wish').value=r.brief;$('wish').focus()},'pill');continue}
  if(liveImage(r.image)){
   const frames=el('div','outputs');content.append(frames);
   for(const name of [r.first,r.image].filter(liveImage)){
    const pic=btn(frames,'',()=>inspectRoom(name),'creation');thumb(pic,name,960);
    if(r.first)pic.append(el('small','',name===r.first?L('原图','Original'):L('补画','Retry')))
   }
   if(r.plan?.duet && r===contextTurn(roomActive) && !roomActive.busy){
    const feedback=el('div','duetFix');
    feedback.append(el('span','',L('互动没画对？','Missed the action?')));
    const label={'牵手':['手没牵上','Hands apart'],'击掌':['手掌没碰到','Missed high five'],'递花':['没有接到花','Missed handoff']}[r.plan.duet];
    if(label)btn(feedback,L(...label),()=>retryDuet(label[0]),'','reset');
    if(r.plan.duet==='递花')btn(feedback,L('送花的人反了','Swap giver'),()=>retryDuet('送花的人反了'));
    content.append(feedback)
   }
   const buttons=el('div','roomActions');content.append(buttons);
   btn(buttons,L('收藏','Favorite'),async()=>{await favorite(r.image);showRoom(false)},favs.includes(r.image)?'liked':'','heart');
   btn(buttons,L('提示词','Prompts'),()=>roomPrompt(r),'','info');
   const preceding=roomActive.turns.slice(0,roomActive.turns.indexOf(r)).findLast(x=>liveImage(x.image));
   if(preceding)btn(buttons,L('前后对比','Compare'),()=>compareTurns(preceding,r),'','compare');
   btn(buttons,L('再画一张','Another version'),()=>sendWish(false,r),'','reset').disabled=!!roomActive.busy;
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
  if(j.image&&j.image!==r.image){if(r.image)r.first=r.image;r.image=j.image;refresh=true;persistRoom()}
  r.progress=done?'':j.message;
  if(done){
   r.error=j.error?j.message:!j.image?L('任务已取消','Cancelled'):'';
   r.review=j.vision;r.first=j.first||r.first;t.busy=false;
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
 const m=modal(L('前后对比','Compare versions'),'roomCompare'),grid=el('div','compareTurns');m.append(grid);
 for(const r of [a,b]){
  const item=el('div'),picture=btn(item,'',()=>inspectRoom(r.image));thumb(picture,r.image,1280);
  item.append(el('p','',r.brief));grid.append(item)
 }
}
function retryDuet(feedback){
 const thread=roomActive;
 ask(L('根据反馈补画一张？','Draw a correction?'),L('保留原图和角色，'+(feedback==='送花的人反了'?'交换送花人和接花人':'改用另一种动作描述')+'，换一个随机种子重新画。','Keep the original, adjust the action or roles and draw with a new seed.'),()=>{
  if(thread===roomActive)sendWish(false,null,feedback)
 })
}
async function sendWish(install=false,again=null,feedback=''){
 const t=roomActive,brief=again?L('再画一张','Another version'):feedback||$('wish').value.trim();
 if(!brief){$('wish').focus();return toast(L('先写下想画的内容吧','Describe your idea first'))}
 if(t.busy)return;
 if(!threads.includes(t)&&threads.length>=60)return toast(L('已保存 60 段对话，请先移除不需要的记录','Remove an old chat first (60 saved)'));
 const prior=contextTurn(t),quality=roomQuality;
 t.busy=true;composeRoom();threadList();
 let r;
 try{
  const scene=again?null:await call('duet_plan',brief,prior?.plan||null);
  const status=await call('writer_status');
  if(!again&&!scene&&!status.ready.length&&!install){
   return ask(L('安装本地画室助手？','Install local assistant?'),L('首次使用需下载约 561 MB，安装后自动画一张。','Download about 561 MB, then draw one image.'),()=>{if(t===roomActive&&brief===$('wish').value.trim())sendWish(true)})
  }
  r={brief,progress:again?L('正在准备新版本…','Preparing a variation…'):L('正在理解你的描述…','Planning your picture…')};
  t.turns.push(r);threads=[t,...threads.filter(x=>x!==t)];
  if(!feedback&&!again&&t.draft?.trim()===brief)t.draft='';
  if(t===roomActive){if(!feedback&&!again&&$('wish').value.trim()===brief)$('wish').value='';showRoom()}else threadList()
  if(!again&&!scene&&!status.ready.length){
   r.progress=L('正在安装本地助手…','Installing assistant…');if(t===roomActive)showRoom();
   const res=await call('writer_run','0.8','',true);if(res.error)throw Error(res.error)
  }
  const plan=again?.plan||scene||await call('imagine',brief,prior?.plan||null);
  if(plan.error||plan.missing)throw Error(plan.error||L('需要先安装助手','Install the assistant first'));
  const job=await buildDrawing(plan,status,!again&&prior?{seed:prior.seed,mode:quality}:null,quality);
  const result=await call('submit',job);
  if(result.error)throw Error(result.error);
  Object.assign(r,{plan,mode:job.mode,seed:job.seed,progress:L('已加入队列','Queued')});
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
 const m=modal(L('这张图的提示词','Image prompts'));
 m.append(el('b','',[turn.mode,recipe.settings?.preset].filter(Boolean).join(' · ')));
 const sections=recipe.positive?[[L('正向','Positive'),recipe.positive],[L('负向','Negative'),recipe.negative]]:
  [[L('旧作品仅保留原始描述','Original description only'),recipe.prompt||turn.plan.text]];
 for(const [label,content] of sections){
  m.append(el('p','',label));
  const field=el('textarea','writerEnglish');field.readOnly=true;field.value=content||'';m.append(field)
 }
}

function duetPicker(){
 const m=modal(L('双人互动','Everyday duets'),'duetPicker');
 const currentPair=contextTurn(roomActive)?.plan.cast||[];
 const people=Object.keys(db.catalog['角色']).filter(k=>db.profiles[db.catalog['角色'][k]]);
 const panel=el('div','duetPanel');m.append(panel);
 panel.append(el('p','',L('选两位角色和一个日常场景。递花时，左边的人送花。此处使用独立场景和日常穿搭。','Choose two characters and a scene. The left character gives the flowers. These scenes use casual outfits.')));
 const selects=[0,1].map(i=>{
  const pick=el('select');
  for(const k of people)pick.add(new Option(k,k));
  pick.value=people.includes(currentPair[i]?.[0])?currentPair[i][0]:people[i+1]||people[i];
  row(panel,i?L('右边','Right'):L('左边','Left'),pick);return pick
 });
 const actions=el('div','bar');panel.append(actions);
 for(const [act,label] of [['牵手','Hold hands'],['击掌','High five'],['递花','Give flowers']]){
  btn(actions,L(act,label),async()=>{
   const [a,b]=selects.map(x=>short(x.value));
   if(a===b)return toast(L('请选择不同的两个人','Choose two different characters'));
   const sentence=a+'和'+b+act;
   const plan=await call('duet_plan',sentence,null);
   if(!plan||!selects.every((s,i)=>s.value===plan.cast[i][0]))return toast(L('角色名有歧义，请选择其他角色','Ambiguous character names'));
   closeModal();sendWish(false,null,sentence)
  },'pill')
 }
}
