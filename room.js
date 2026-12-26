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
 const rows=threads.filter(t=>t.turns.length).map(t=>({turns:t.turns.filter(r=>r.plan||r.reply).map(r=>({
  reply:r.reply,pending:r.pending,subject:r.subject,base:r.base,
  brief:r.brief,plan:r.plan,mode:r.mode,seed:r.seed,image:r.image,first:r.first,review:r.review,error:r.error
 }))})).filter(t=>t.turns.length);
 call('save_chats',rows,++roomSerial).catch(()=>toast(L('对话保存失败','Could not save conversation')))
}
function roomLanguage(){
 for(const [key,zh,en] of [['fresh','新对话','New chat'],['roomAlbum','我的图库','Gallery'],['roomStars','我的收藏','Favorites'],['roomSettings','设置与帮助','Settings']])$(key).querySelector('span').textContent=L(zh,en);
 $('simpleMode').lastChild.textContent=L('对话画室','Chat studio');$('expertMode').lastChild.textContent=L('高级模式','Advanced');
 $('findThread').placeholder=L('搜索对话','Search chats');$('findThread').setAttribute('aria-label',$('findThread').placeholder);
 $('pastLabel').textContent=L('最近对话','Recent chats');$('tipTitle').textContent=L('小猫贴士','Studio tip');
 $('tipBody').textContent=L('想换衣服或背景？画好后接着说就行。','Ask for a new outfit or background after drawing.');
 $('enterTip').textContent=L('Enter 发送　Shift + Enter 换行','Enter to send · Shift + Enter for a new line');
 showRoom()
}
async function initRoom(){
 threads=(await call('chat_history')).filter(t=>t.turns?.length);
 for(const t of threads)for(const r of t.turns)if(!r.image&&!r.error&&!r.reply)r.error=L('上次任务中断，请重新发送','Interrupted. Send again.');
 roomQuality=db.fine?'精细插画':'快速预览';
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
  status.textContent=r.error||r.progress||(liveImage(r.image)?L('画好啦，看看这张。','Here’s your illustration.'):L('图片已从图库移除','Image no longer in the gallery'));
  if(r.error){btn(content,L('重新填入','Edit and retry'),()=>{$('wish').value=r.brief;$('wish').focus()},'pill');continue}
  const parent=versions[r.base];
  if(r.image){
   versions.push(r);
   const n=versions.length;
   status.textContent=L('第 '+n+' 张','Image '+n)+(parent?L(' · 基于第 '+(r.base+1)+' 张',' · From image '+(r.base+1)):'')+(liveImage(r.image)?'':' · '+status.textContent)
  }
  if(liveImage(r.image)){
   const frames=el('div','outputs');content.append(frames);
   for(const name of [r.first,r.image].filter(liveImage)){
    const pic=btn(frames,'',()=>inspectRoom(name),'creation');thumb(pic,name,960);
    if(r.first)pic.append(el('small','',name===r.first?L('原图','Original'):L('补画','Retry')))
   }
   const buttons=el('div','roomActions');content.append(buttons);
   btn(buttons,L('收藏','Favorite'),async()=>{await favorite(r.image);showRoom(false)},favs.includes(r.image)?'liked':'','heart');
   btn(buttons,L('提示词','Prompts'),()=>roomPrompt(r),'','info');
   const preceding=liveImage(parent?.image)?parent:r.base!=null?null:roomActive.turns.slice(0,roomActive.turns.indexOf(r)).findLast(x=>liveImage(x.image));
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
function readTurn(t,brief){
 const history=t.turns.filter(r=>r.plan&&!r.error);
 const last=t.turns.at(-1);
 let prior=history.at(-1),text=brief.trim();
 if(/^(?:先|这次)?(?:算了|不画了|别画了|不用改了|不改了|取消|取消修改|先不画|先不改|never mind|cancel)[吧啦。！! ]*$/i.test(text))
  return {reply:L('好，先不改。','Okay, no changes.')};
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
  const index=['上','上一'].includes(key)?history.length-2:['上上','上上一'].includes(key)?history.length-3:
   /^第\d/.test(key)?Number(key.slice(1))-1:key.startsWith('第')?cn-1:0;
  prior=history[index];
  if(!prior)return {reply:L('没找到那一版，想从第几张开始改？','Which image should I use?')};
  text=text.slice(which[0].length).trim();
  if(/^(?:改|修改|接着改|继续改)?[吧。！! ]*$/.test(text))return {prior,reply:L('想在这一版上改哪里？','What should change in that version?'),base:index}
 }else if(last?.reply&&last.base!=null){
  prior=history[last.base]
 }
 const base=history.indexOf(prior);
 if(!which&&last?.pending&&/^(?:是|改|就|要|让)?(?:左边|右边|左侧|右侧|两个人|他们|她们|两个|两人)(?:的)?(?:那个|那个人|的人|人|女孩|男孩|都)?[。！! ]*$/.test(text)){
  text=(text.includes('左')?'左边':text.includes('右')?'右边':'两人都')+last.pending
 }
 if(prior&&/^(?:请|再|帮我|给我)*(?:重新画一张|重新画|重画一张|重画|再画一张|换一张|再来一张|重来|再试一次|try again)[吧啊。！! ]*$/i.test(text))
  return {again:prior,prior};
 const complaint=/^(?:(?:这|那|上)一?(?:版|次|张)(?:图)?|感觉|还是|好像|画得|画的|画|完全|有点|都|很|不太|太|并没有|又|你|这个|双人|两个人)*(?:(动作|表情|背景|场景|服装|衣服|人物|互动|姿势|颜色|光线|构图|画面|效果)(?:画得|画的|还是|完全|都|有点)?)?(?:不对|不准确|画错了|错了|反了|不太对|不好看|不满意|没画对|没改|没有变化|没有互动|没互动|各干各的|不自然|不协调|不行|不合适|很差|太差了|太怪了|不喜欢)(?:了|啊|呀|吧|呢|嘛|啦|！|!|\s)*(?:[，,。；;：:]\s*|$)/;
 const feedback=text.match(complaint);
 if(feedback){
  text=text.slice(feedback[0].length).trim();
  if(!text){
   const part=feedback[1];
   return {base,subject:part,reply:prior?L(part?'你希望'+part+'改成什么样？其他部分我会沿用。':'具体想改哪里？接着说就好，不用重输整段描述。','What should change? You can keep the rest of the description.'):L('你希望画面是什么样的？','What would you like to draw?')}
  }
 }
 if(/^(?:我想要的|我要的|我说的)?不是.+[，,]?(?:而是|应该是)/.test(text)){
  text=text.replace(/^(?:我想要的|我要的|我说的)?不是(.+?)[，,]?(?:而是|应该是)(.+)$/,'把$1换成$2')
 }
 const subject=feedback?.[1]||(!which&&last?.subject);
 if(subject&&!text.startsWith('把')&&/^(背景|场景|动作|衣服|服装|表情|姿势|构图)$/.test(subject)&&!text.includes(subject)){
  text=subject+'换成'+text.replace(/^(?:应该是|应该|我要的是|我想要|我要|请|换成|改成|改为|要|是)+/,'')
 }
 return {text,prior,base}
}
async function sendWish(install=false,again=null){
 const t=roomActive,brief=again?L('再画一张','Another version'):$('wish').value.trim();
 if(!brief){$('wish').focus();return toast(L('先写下想画的内容吧','Describe your idea first'))}
 if(t.busy)return;
 if(!threads.includes(t)&&threads.length>=60)return toast(L('已保存 60 段对话，请先移除不需要的记录','Remove an old chat first (60 saved)'));
 const intent=again?{prior:contextTurn(t)}:readTurn(t,brief);
 const {prior}=intent,quality=roomQuality;
 if(intent.reply){
  const {reply,base,subject}=intent;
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
  r={brief,progress:again?L('正在准备新版本…','Preparing a variation…'):L('正在理解你的描述…','Planning your picture…')};
  t.turns.push(r);threads=[t,...threads.filter(x=>x!==t)];
  if(!again&&t.draft?.trim()===brief)t.draft='';
  if(t===roomActive){if(!again&&$('wish').value.trim()===brief)$('wish').value='';showRoom()}else threadList()
  if(!variation&&!status.ready.length){
   r.progress=L('正在安装本地助手…','Installing assistant…');if(t===roomActive)showRoom();
   const res=await call('writer_run','0.8','',true);if(res.error)throw Error(res.error)
  }
  const plan=variation?.plan||await call('imagine',intent.text,prior?.plan||null);
  if(plan.error?.includes('左边还是右边')){
   Object.assign(r,{reply:L('想改左边、右边，还是两个人都改？','Left, right, or both?'),pending:intent.text,base:intent.base,progress:''});
   t.busy=false;persistRoom();return
  }
  if(plan.error||plan.missing)throw Error(plan.error||L('需要先安装助手','Install the assistant first'));
  const job=await buildDrawing(plan,status,!variation&&prior?{seed:prior.seed,mode:quality}:null,quality);
  const result=await call('submit',job);
  if(result.error)throw Error(result.error);
  const base=t.turns.filter(x=>x.plan&&!x.error).indexOf(variation||prior);
  Object.assign(r,{base,plan,mode:job.mode,seed:job.seed,progress:L('已加入队列','Queued')});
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
