// Artwork is requested only for visible cards. Keep the user's gallery separate.
function sampleImage(parent,slot){
 const img=el('img','sampleImage');img.alt=slot.split('/').slice(1).join('/');
 img.dataset.sample=slot;parent.append(img);observer.observe(img)
}
function portrait(box,name){
 const slot='角色/'+name,local=[db.covers[slot],examples[slot]].find(f=>f&&files.some(x=>x[1]===f));
 if(name&&showLocalCards&&local)thumb(box,local,256);
 else if(db.samples.includes(slot))sampleImage(box,slot);
 else{
  const avatar=el('div','avatar',short(name).slice(0,1)||'+');
  avatar.style.setProperty('--tone',name?name.charCodeAt(name.length-1)%360:344);box.append(avatar)
 }
}
function boundaries(n,splits){
 return [0,...(splits?.length===n-1?splits:Array.from({length:n-1},(_,i)=>Math.round(100*(i+1)/n))),100]
}
function drawLineup(container){
 const row=el('div','miniLineup'),edges=boundaries(d.cast.length,d.splits);
 d.cast.forEach(([name],i)=>{
  const tile=btn(row,'',()=>picker('角色',i,0));
  tile.style.width=(edges[i+1]-edges[i])+'%';tile.title=name||L('选择角色','Choose character');
  portrait(tile,name);tile.append(el('span','',String(i+1)))
 });
 container.append(row)
}
function arrangeCast(){
 const m=modal(L('多人构图','Group composition'),'layout');
 let actors=d.cast.map(row=>row.slice()),edges=boundaries(actors.length,d.splits);
 const scene=el('div','castStage'),bar=el('div','bar'),readout=el('p');
 m.append(el('p','',L('拖动头像交换站位，拖动竖线调整每个人的范围。动作、表情和衣服会随人物移动。','Drag portraits to swap positions. Move dividers to resize regions. Each person keeps their pose, expression and outfit.')),scene,readout,bar);
 function swap(i,j){[actors[i],actors[j]]=[actors[j],actors[i]];paint()}
 function paint(){
  release(scene);
  const tiles=[],handles=[];
  function size(){
   const amounts=[];
   tiles.forEach((tile,i)=>{
    const width=edges[i+1]-edges[i];
    tile.style.width=width+'%';amounts.push(width+'%');
    if(i){handles[i-1].setAttribute('aria-valuemin',edges[i-1]+16);handles[i-1].setAttribute('aria-valuemax',edges[i+1]-16);handles[i-1].style.left=edges[i]+'%';handles[i-1].setAttribute('aria-valuenow',edges[i])}
   });
   readout.textContent=amounts.join('   /   ')+L('　·　分区引导会影响生成，实际位置可能有偏差。',' · Regional guidance is approximate.')
  }
  actors.forEach(([name],i)=>{
   const tile=el('div','actorSlot');tiles.push(tile);scene.append(tile);
   const body=el('div','actorPortrait');tile.append(body);portrait(body,name);
   tile.append(el('b','',short(name)||L('空位 ','Slot ')+(i+1)));
   const buttons=el('div','actorArrows');tile.append(buttons);
   if(i)btn(buttons,'←',()=>swap(i,i-1));
   if(i<actors.length-1)btn(buttons,'→',()=>swap(i,i+1));
   body.onpointerdown=e=>{
    e.preventDefault();body.setPointerCapture(e.pointerId);
    body.onpointermove=move=>{
     tiles.forEach(t=>t.classList.toggle('hoverSlot',t.contains(document.elementFromPoint(move.clientX,move.clientY))))
    };
    body.onpointerup=end=>{
     const target=document.elementFromPoint(end.clientX,end.clientY);
     const j=tiles.findIndex(t=>t.contains(target));if(j!==-1&&j!==i)swap(i,j);else tiles.forEach(t=>t.classList.remove('hoverSlot'))
    };
    body.onpointercancel=paint
   }
  });
  for(let i=1;i<actors.length;i++){
   const handle=btn(scene,'⋮',()=>{},'regionGrip');handles.push(handle);
   handle.setAttribute('role','slider');handle.setAttribute('aria-label',L('分区边界 ','Divider ')+i);
   const set=x=>{edges[i]=Math.max(edges[i-1]+16,Math.min(edges[i+1]-16,Math.round(x)));size()};
   handle.onpointerdown=e=>{handle.setPointerCapture(e.pointerId)};
   handle.onpointermove=e=>{
    if(handle.hasPointerCapture(e.pointerId)){
     const rect=scene.getBoundingClientRect();set(100*(e.clientX-rect.left)/rect.width)
    }
   };
   handle.onkeydown=e=>{if(['ArrowRight','ArrowLeft'].includes(e.key)){e.preventDefault();set(edges[i]+(e.key==='ArrowRight'?1:-1))}}
  }
  size()
 }
 btn(bar,L('均分','Equal'),()=>{edges=boundaries(actors.length);paint()});
 btn(bar,L('突出左侧','Lead left'),()=>{edges=actors.length===2?[0,60,100]:actors.length===3?[0,44,72,100]:[0,37,58,79,100];paint()});
 if(actors.length>2)btn(bar,L('突出中间','Center'),()=>{edges=actors.length===3?[0,26,74,100]:[0,18,50,82,100];paint()});
 btn(bar,L('左右翻转','Mirror'),()=>{actors.reverse();edges=edges.reverse().map(x=>100-x);paint()});
 bar.append(el('div','grow'));btn(bar,L('取消','Cancel'),closeModal,'quiet');
 btn(bar,L('应用分区引导','Apply guidance'),()=>{d.cast=actors;d.splits=edges.slice(1,-1);d.regional=true;closeModal();update()},'primary');
 paint()
}
function sampleDraft(key,name){
 const sample=defaults();sample.mode=db.fast?'快速预览':'精细插画';sample.choices[key]=name;
 sample.text=key==='角色'?'portrait, head and shoulders, centered face, soft light, gentle smile, floral bokeh':
 '1girl, solo, adult woman, short brown hair, full body, feet visible, soft light, clean pastel backdrop'+(key==='动作'?', white blouse, navy pleated midi skirt':'');
 return sample
}
async function previewOne(key,name,button,message){
 if(!db.fast&&!db.fine)return setupGuide();
 button.disabled=true;
 try{
  const job=await call('submit',sampleDraft(key,name));
  message.textContent=job.error||L('样图已加入队列，完成后保存在图库。','Queued. The sample will appear in Gallery.');
 }finally{button.disabled=false}
}

async function fillPortraits(){
 if(!db.fast&&!db.fine)return setupGuide();
 const missing=(prefs.roles||[]).filter(name=>{
  const slot='角色/'+name;
  return db.catalog['角色'][name]&&!db.samples.includes(slot)&&
    !files.some(x=>x[1]===db.covers[slot]||x[1]===examples[slot])
 }).slice(0,8);
 if(!missing.length)return toast(L('请先给缺少头像的角色点星标。','Star characters without portraits first.'));
 const m=modal(L('补齐常用头像','Fill missing portraits'));
 m.append(el('p','',L('将按顺序生成 '+missing.length+' 张头像并保存到本机图库。不会改变当前草稿。每批最多 8 张。','Queue '+missing.length+' portraits to your gallery without changing your draft. Up to 8 per batch.')));
 const names=el('div','batchRoles');m.append(names);
 for(const name of missing)names.append(el('span','pill',short(name)));
 const row=el('div','bar');m.append(row);
 const cancel=btn(row,L('取消','Cancel'),closeModal,'quiet');
 const start=btn(row,L('加入生成队列','Queue portraits'),async()=>{
  start.disabled=cancel.disabled=true;
  let count=0;
  try{
   for(const name of missing){
    const r=await call('submit',sampleDraft('角色',name));
    if(r.error)throw new Error(r.error);
    count++
   }
   if(start.isConnected)closeModal();
   toast(L('已加入 '+count+' 张头像任务。','Queued '+count+' portraits.'))
  }catch(e){toast(String(e));if(start.isConnected)closeModal()}
 },'primary','spark')
}
