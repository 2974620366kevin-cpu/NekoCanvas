let prefs={lang:'zh',auto:false,seen:false};
const L=(zh,en)=>prefs.lang==='en'?en:zh;
const labels=new Map();
for(const line of `创作空间|Workspace
工作空间|Workspace
画布|Canvas
图库|Gallery
收藏|Favorites
角色|Character
增强包|Add-ons
目录|Folder
设置|Settings
本地运行|Local
生成队列|Queue
设置与帮助|Settings & help
今天，想画什么？|What will you draw today?
输入灵感，或从喜欢的角色开始。|Describe a moment or pick a favorite character.
试试示例|Try a prompt
对比|Compare
结束对比|End comparison
专注模式 · F|Focus · F
选择另一张图进行对比|Compare another image
最近作品|Recent
全部作品|All
作品图库|Gallery
收藏作品|Favorites
加载更多|Load more
搜索角色、文件或提示词|Search characters, files or prompts
创作设置|Studio
重置|Reset
单人创作|Solo
多人合绘|Group
画面描述|Prompt
整理提示词|Tidy prompt
撤销整理|Undo
填入示例|Example
检查描述|Review
灵感预设|Presets
清空|Clear
场景|Scene
服装|Outfit
画风|Style
动作|Pose
表情|Expression
袜装|Hosiery
面部细节|Features
参考图|Reference
参考已选|Ref. set
增强已启用|Active
画质|Quality
快速预览|Quick
精细插画|Fine
高清细化|HD
高级设置|Advanced
随机种子|Random seed
固定种子|Fixed seed
生成图片|Generate
加入队列|Queue
适应|Fit
人物站位|Cast
添加人物|Add
选择角色|Character
动作 / 服装|Pose / Outfit
人物互动|Interaction
各自动作|Individual poses
并肩散步|Walk together
相视而笑|Exchange smiles
一起比耶|Peace signs
合影搭肩|Group photo
围桌喝茶|Tea time
一起看书|Read together
共赏烟花|Watch fireworks
乐队合奏|Perform together
一起奔跑|Run together
一起赏樱|Cherry blossoms
双人 · 牵手散步|Hold hands
双人 · 击掌|High five
双人 · 递花|Offer flowers
双人 · 共撑一把伞|Share umbrella
双人 · 钢琴伴唱|Piano and vocals
双人 · 拍照|Take a photo
双人 · 送礼物|Give a gift
搜索中文、作品或英文关键词|Search by title, name or English keyword
自定义角色|New character
不使用|None
名称|Name
保存并使用|Save & use
返回|Back
取消|Cancel
确认|Confirm
删除|Delete
确认删除|Confirm delete
我的 · 编辑|Mine · Edit
没有匹配的预设|No matching presets
给这张卡片起个名字|Name this preset
建议用英文短语。已安装本地翻译时也可输入中文，保存后会转为英文。|Use English phrases. Local translation can convert Chinese on save.
导出尺寸|Export size
原尺寸|Original
长边 2K|2K
长边 4K|4K
质量词方案|Quality tags
Anima 推荐|Anima default
我的原有预设|Legacy
面部细化|Face refinement
手部修复 · 实验|Hands · experimental
多人分区引导|Regional guidance
留空随机|Leave blank for random
用画布作品的种子|Use canvas seed
完成|Done
打开图片目录|Open output folder
本机检查与安装指南|Setup & diagnostics
打开经典版|Classic mode
新作品会保存在这里|Your work will appear here
重置创作设置|Reset studio
清空本次描述、预设与参数，保留图库作品。|Clear prompt, selections and settings? Your images will stay.
本机增强包|Local add-ons
在线搜索与导入|Search & import
关闭|Close
影响强度|Strength
触发词|Trigger words
选择本地图片|Choose image
使用画布作品|Use canvas
参考对象|Reference target
角色和画风|Character & style
仅画风|Style only
相似度|Similarity
移除参考图|Remove reference
复用|Reuse
重绘|Repaint
作品信息|Image details
移到回收站|Move to trash
移到回收站？|Move to trash?
文本编码|Text encoder
图像解码|VAE
中文翻译|Translation
手部修复|Hand repair
双人 · 整理围巾|Adjust scarf
正在生成|Rendering
等待中|Waiting
最近任务|Recent jobs
暂无任务。点击生成图片，工作台会按顺序完成每组设置。|No jobs yet. Click Generate to start a batch.
优先|Prioritize
停止本组|Stop batch
选择参考图会切换至单人创作，并关闭增强包。|A reference switches to solo mode and disables add-ons.
添加自定义角色|Create a character
角色中文名|Display name
英文标签|English tag
所属作品|Series
辨识特征|Features
保存到角色库|Save character
同名自定义角色会更新，请确认拼写。|Saving the same name replaces your previous entry.
未发现常见的构图、人数或视线冲突。|No common framing, cast or gaze conflicts found.
这里展示预设和手写描述。生图时会再补充角色特征与质量词。|Character details and quality tags are added during generation.
已使用人物和互动设置|Using cast and interactions
均衡|Balanced
自由发挥|Loose
紧跟参考|Close
请填写名称和描述。|Enter a name and description.
正在保存…|Saving…
编辑|Edit
增强包库|Add-on library
增强包  /  LoRA|Add-ons / LoRA
搜索|Search
推荐|For you
热门|Popular
已安装|Installed
导入本地文件|Import file
仅显示 Anima 候选。请核对作品和作者说明。|Anima results only. Check the source and author notes.
正在查找增强包…|Searching…
输入角色名，或粘贴 Civitai / Hugging Face 链接|Character, Civitai or Hugging Face link
没有找到，试试英文短名或粘贴作者链接。|Try a shorter English name or paste a link.
触发词（没有可留空）|Trigger words (optional)
公开包可直接下载。需登录时选择浏览器下载，软件会等待并校验下载目录中的文件。|For restricted files use Browser download. The app checks your Downloads folder.
选用|Use
下载并选用|Download & use
浏览器下载|Browser download
选文件|Pick file
作者页面|Source
取消等待|Cancel
记住此角色的设置|Remember for character
解除该角色的绑定|Unlink character
建议从 0.65 开始。增强包影响整幅画，不能和参考图同时使用。|Start at 0.65. Add-ons affect the whole image and cannot be combined with a reference.
细化会额外占用显存。2K / 4K 导出采用等比缩放。|Refinement needs extra VRAM. 2K and 4K exports resize proportionally.
发型、瞳色、配饰等|Hair, eyes, accessories
重新框选|Change crop
框选人物|Crop character
已收藏|Added to favorites
已取消收藏|Removed from favorites
已移到回收站|Moved to trash
拖动分界线查看差异　·　Esc 结束|Drag to compare · Esc to exit
选择左侧对照作品|Choose comparison
对比原图|Compare original
暂无其他作品|No other images
无法读取图片|Cannot read image
没有可读取的提示词|Prompt unavailable
未找到|Missing
新增|Add
选择|Choose
增强包库 · 国内直连|Add-on library (CN Direct)
国内直连（推荐）|CN Direct (Recommended)
魔搭 ModelScope|ModelScope
HF 镜像|HF Mirror
Civitai 国际源|Civitai (Global)
在线搜索（国内直连）|Search online (CN)
导入文件（可多选）|Import files
导入文件|Import file
导入文件夹|Import folder
打开目录|Open folder
本机已装|Installed
精选|Featured
全部类别|All types
质感增强|Detail boost
全部画风|All styles
轻画风 · @画师|Light · @artist
经典画风|Classic
全部|All
仅收藏|Favorites
细化作品|Refined
局部修改|Local edits
复制提示词|Copy prompt
复制种子|Copy seed
查哈希补词|Lookup hash
叠加|Stack
叠加选用|Stack & use
下载并叠加|Download & stack
增强包 / LoRA（最多叠加 3 层）|Add-ons / LoRA (up to 3)
RescaleCFG 线条优化（精细模式）|RescaleCFG line polish (Fine)
语义精准引导（CFG-Zero*）|Semantic alignment (CFG-Zero*)
画风 / 增强|Style / LoRA`.split('\n')){const [zh,en]=line.split('|');labels.set(zh,en)}
const sourceText=new WeakMap();
function english(s){
 if(s.endsWith('  未找到'))return english(s.slice(0,-5))+' · Missing';
 if(s.endsWith('  ✓'))return english(s.slice(0,-3))+' ✓';
 if(s.includes(' 个候选 ·'))return s.split(' ')[0]+' results';
 if(s.includes(' · 仅检查文件'))return s.split(' · 仅检查文件')[0]+' · File checks only';
 if(s==='仍然生成吗？')return 'Generate anyway?';
 if(s.includes('采样 ')&&s.includes(' 步'))return 'Sampling '+s.split('采样 ')[1].replace(' 步','');
 if(s.startsWith('正在生成精细')||s.startsWith('正在生成快速'))return 'Rendering…';
 if(s==='正在启动本地 ComfyUI…')return 'Starting local ComfyUI…';
 if(s==='正在本地整理中文提示词…')return 'Translating locally…';
 if(labels.has(s))return labels.get(s);
 if(/^\d+ 字$/.test(s))return s.replace('字','chars');
 if(s==='1 张')return '1 img';
 if(/^\d+ 张$/.test(s))return s.replace('张','imgs');
 if(s.startsWith('例如 '))return 'e.g. '+s.slice(3);
 if(s.startsWith('描述你想画的场景'))return 'Describe the scene, pose and lighting…';
 if(s.startsWith('我的预设 ·'))return s.replace('我的预设','Mine');
 if(s.startsWith('本地创作 ·'))return 'Local studio · Anima + ComfyUI. Drafts save automatically.';
 if(s.startsWith('快捷键'))return 'Ctrl + Enter to draw · F to focus · Esc to return. Scroll to zoom, drag to pan.';
 if(s.startsWith('经典版仍'))return 'Classic mode shares your gallery and installed models.';
 const pair=s.match(/^(选择|编辑|新增)(.+)$/);
 return pair&&labels.has(pair[2])?labels.get(pair[1])+' '+labels.get(pair[2]):s
}
function localize(root){
 if(root.nodeType===3){
  if(root.parentElement?.closest('script,style,textarea,pre,article,.option')||root.parentElement?.matches('.preset.has span'))return;
  const prev=sourceText.get(root),raw=prev&&prev.out===root.data?prev.raw:root.data;
  const out=L(raw,raw.replace(raw.trim(),english(raw.trim())));
  if(root.data!==out){sourceText.set(root,{raw,out});root.data=out}
  return
 }
 if(root.nodeType!==1||root.matches('script,style,svg,article'))return;
 for(const key of ['placeholder','title']){
  if(root.hasAttribute(key)){const attr=root.getAttributeNode(key),raw=sourceText.get(attr)?.raw||attr.value;
   sourceText.set(attr,{raw});attr.value=L(raw,english(raw))}
 }
 for(let child of root.childNodes)localize(child)
}
function language(m,again){
 const b=el('div','bar');m.append(b);
 for(const [code,name] of [['zh','简体中文'],['en','English']])btn(b,name,async()=>{
  prefs.lang=code;await remember();render();setLanguage();again()
 },prefs.lang===code?'pill on':'pill')
}
function setLanguage(){document.documentElement.lang=prefs.lang;localize(document.body);if(window.ready)roomLanguage()}
const remember=()=>call('preferences',prefs.lang,prefs.auto,prefs.seen);
function startTour(){
 Object.assign(prefs,db.prefs);
 if(!db.prefs?.lang&&!navigator.language.startsWith('zh'))prefs.lang='en';
 render();setLanguage();
 new MutationObserver(records=>{if(prefs.lang==='en')for(const r of records){
  if(r.type==='characterData')localize(r.target);else for(const n of r.addedNodes)localize(n)
 }}).observe(document.body,{childList:true,subtree:true,characterData:true});
 $('dialog').addEventListener('close',()=>{if(!prefs.seen){prefs.seen=true;remember()}});
 if(!prefs.seen){prefs.seen=true;remember()}
 else if(prefs.auto)call('check_version').then(r=>{if(r.tag)toast(L('发现新版本，请打开设置 · ','Update in Settings · ')+r.tag)})
}
async function tour(){
 const m=modal(L('欢迎来到 NekoCanvas','Welcome to NekoCanvas'),'welcome');
 language(m,tour);
 const hero=el('div','welcomeHero');hero.innerHTML='<svg viewBox="0 0 64 64"><use href="#cat"/></svg>';
 hero.append(el('b','',L('你的二次元插画创作乐园','Your Anime Illustration Playground')));m.append(hero);
 const hint=el('p','',L('正在检查本机模型…','Checking local models…'));m.append(hint);
 const steps=[[L('选角色','Cast'),L('点开角色卡，也可以直接输入描述。','Choose a character or type a prompt.')],
 [L('搭配画面','Style'),L('选择场景和动作，点「新增」保存自己的搭配。','Pick a scene and pose. Use Add to save personal cards.')],
 [L('开始画画','Draw'),L('按 Ctrl + Enter 生成，在图库找回作品。','Press Ctrl + Enter to draw. Find your work in Gallery.')]];
 steps.forEach(([title,desc],i)=>{let line=el('div','tourLine');line.append(el('b','',String(i+1).padStart(2,'0')+'  '+title),el('span','',desc));m.append(line)});
 let bar=el('div','bar');m.append(bar);
 async function finish(){prefs.seen=true;await remember();closeModal()}
 btn(bar,L('进入工作台','Open studio'),finish,'quiet');bar.append(el('div','grow'));
 if(!d.text&&!Object.values(d.choices).some(Boolean)&&!d.multi&&!d.pack&&!d.reference)
  btn(bar,L('试试雨后花园','Try a sunlit garden'),async()=>{await finish();example()},'primary','spark');
 const {checks:c}=await call('setup',prefs.lang);
 const ok=c['文本编码']&&c['图像解码']&&(c['精细插画']||c['快速预览']);
 hint.textContent=ok?L('✓ 本机基础模型文件已就绪','✓ Base model files found'):L('缺少基础模型，请运行 Setup-NekoCanvas.bat','Missing models. Run Setup-NekoCanvas.bat');
 hint.style.color=ok?'#287762':'#ac465d';
 if(!ok)btn(m,L('检查缺少的组件','Check missing files'),setupGuide)
}
function optionsPanel(m){
 language(m,settings);
 const bar=el('div','bar');m.append(bar);btn(bar,L('新手引导','Quick tour'),tour);
 const check=btn(bar,L('检查更新','Check updates'),()=>query(),'primary');
 btn(bar,'GitHub ↗',()=>call('releases'));
 btn(bar,L('桌面快捷方式','Desktop shortcut'),async()=>{
  const code=await call('shortcut');
  toast(code===0?L('桌面快捷方式已就绪','Desktop shortcut ready'):code===2?L('已有其他程序使用此名称','Name in use by another application'):L('快捷方式创建失败','Could not create shortcut'))
 });
 let auto=el('input');auto.type='checkbox';auto.checked=prefs.auto;
 auto.onchange=()=>{prefs.auto=auto.checked;remember()};
 row(m,L('启动时通过 GitHub 检查新版','Check GitHub on startup'),auto);
 let info=el('p');m.append(info);
 async function query(){
  check.disabled=true;info.textContent=L('检查中…','Checking…');
  const r=await call('check_version');check.disabled=false;
  info.textContent=r.error?L('检查失败，可点击 GitHub 查看。','Check failed. Try GitHub.'):r.tag?L('发现新版 ','New version ')+r.tag:L('没有更新的正式版本。','No newer stable release.');
  if(r.sha){info.append(L(' · 复制设置和预设，保留原版，共用图库。',' · Copies settings and presets, keeps this version and shares the gallery.'));check.disabled=true;let get=btn(m,L('下载并安装到新目录','Install side by side'),async()=>{
   get.disabled=true;info.textContent=L('正在下载…','Downloading…');
   const ok=await call('get_version',r.tag);get.disabled=ok;
   info.textContent=ok?L('安装完成。关闭当前程序后，从新文件夹启动。保留旧目录，两个版本共用图库。','Installed. Close this version and start from the new folder. Keep the old folder for the shared gallery.'):L('下载失败，请重试或访问 GitHub。','Download failed. Retry or open GitHub.')
  },'primary')}
 }
}
