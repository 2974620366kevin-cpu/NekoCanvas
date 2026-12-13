// Trusted, bundled illustration recipes only. Never insert prompt text into SVG.
function sketch(kind,recipe){
 const [title,spec]=recipe.split('|'),parts=spec.split(' '),has=t=>parts.includes(t);
 const ink='#58465f',white='#fff9ef',rose='#ed8294';
 const path=(d,f='none',s=ink,w=1.4)=>`<path d="${d}" fill="${f}" stroke="${s}" stroke-width="${w}"/>`;
 const box=(x,y,w,h,f,r=0)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${f}"/>`;
 const dot=(x,y,r,f)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${f}"/>`;
 const rep=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)).join('');
 const prop=(x,y,size,text)=>`<text x="${x}" y="${y}" text-anchor="middle" font-family="Segoe UI Emoji" font-size="${size}">${text}</text>`;
 let svg='',bg='#fbeaf0';
 if(kind==='服装'){
  const palette={cream:'#f4ddc1',blush:'#f6adc3',snow:white,slate:'#787b95',navy:'#394566',sky:'#a1d4ea',red:'#ce435b',ink:'#38354b',cocoa:'#895c55',mint:'#87ccb9',sage:'#91ab82',blue:'#5b83b7',violet:'#ac92ce',sand:'#d5a676',wine:'#873955',gold:'#f7c34c',silver:'#9ba9bf'};
  const a=palette[parts[0]],b=palette[parts[1]],y=has('long')||has('hakama')||has('kimono')?98:84;
  bg=['#fff1e1','#fce8ed','#e9edf9','#e6f5ef'][Object.keys(palette).indexOf(parts[1])%4];
  svg=dot(50,53,45,'#ffffff80')+path('M46 9C46 1 58 4 51 11L50 14L24 26H76L50 14','none','#ba8d72',2);
  if(has('hoodie'))svg+=path('M33 24Q28 5 50 8Q72 5 67 24Z',a);
  const wide=has('kimono')||has('hakama'),top=has('straps')?b:a;
  svg+=path(wide?'M40 17L15 26V65H31L36 38L37 54H63L64 38L69 65H85V26L60 17Z':'M41 17L28 22Q24 23 22 32L14 57L26 62L34 36L37 52H63L66 36L74 62L86 57L78 32Q76 23 72 22L59 17Z',a);
  svg+=path('M41 17Q50 25 59 17L50 36Z',white);
  if(has('pants'))svg+=path('M36 48L30 98H46L50 64L54 98H70L64 48Z',b);
  else{
   const edge=has('kimono')?29:has('lace')?8:14;
   svg+=path(`M36 48Q${edge+4} 65 ${edge} ${y}Q50 ${y+10} ${100-edge} ${y}Q${96-edge} 65 64 48Z`,b);
   svg+=rep(5,i=>path(`M${38+i*6} 51L${edge+10+i*(80-edge*2)/4} ${y-1}`,'none','#35274338',1.6));
   if(has('plaid'))svg+=rep(4,i=>path(`M${30-i*4} ${56+i*7}h${40+i*8}`,'none','#fff7dc99',2));
   if(has('floral'))svg+=rep(7,i=>prop(29+i*7,62+i%3*9,9,'🌸'));
   if(has('lace')||has('maid'))svg+=rep(11,i=>dot(14+i*7.2,y-3+Math.sin(i*.314)*5,3.6,white));
  }
  if(has('straps')||has('maid'))svg+=path('M34 20L39 18L44 33H56L61 18L66 20L62 48H38Z',has('maid')?white:top);
  if(has('maid'))svg+=path('M38 48L25 73Q50 87 75 73L62 48Z',white);
  if(wide)svg+=path('M40 17L56 43H64L45 19M60 17L41 43H49L65 20',white);
  if(has('coat')||has('armor'))svg+=path('M37 19L32 27L40 30L37 33L50 47L63 33L60 30L68 27L63 19L50 38Z',has('armor')?'#d5e1ed':a)+dot(46,43,2,'#e8bc61')+dot(54,43,2,'#e8bc61');
  if(has('sailor'))svg+=path('M30 22L40 17L50 33L60 17L70 22L50 38Z',a===white?'#485786':white);
  if(has('cape'))svg+=path('M40 16Q22 18 11 53Q35 61 50 33Q65 61 89 53Q78 18 60 16Z',a);
  svg+=box(36,45,28,wide?10:5,wide?'#e4aa61':ink,1)+box(47,45,6,5,'#ffdb8d',1);
  if(has('scarf'))svg+=path('M34 14Q50 20 66 14L68 24L55 27L62 55L52 57L45 27L32 24Z',rose);
  else if(has('cross'))svg+=box(55,27,10,4,'#e95361')+box(58,24,4,10,'#e95361');
  else if(!wide&&!has('coat')&&!has('armor'))svg+=path('M50 30L41 25V35L50 31L59 35V25Z',rose)+dot(50,30,2.5,'#ffda8d');
 }else if(kind==='动作'){
  bg='#e9efff';
  const [x,y,ax,ay,bx,by,cx,cy,dx,dy,j,k,l,m,n,o,p,q]=parts.map(Number);
  const X=x+(has('bow')?-8:has('look')?-4:0),Y=y-15;
  svg=dot(50,53,45,'#ffffff88')+box(17,98,66,4,'#41466518',3);
  if(has('rail'))svg+=box(0,47,100,4,'#8c97bc')+box(17,51,3,45,'#8c97bc')+box(80,51,3,45,'#8c97bc');
  if(has('seat')||has('piano'))svg+=box(16,64,64,6,'#bd886e',2)+box(22,70,4,28,ink)+box(73,70,4,28,ink);
  if(has('steps'))svg+=box(5,65,83,33,'#c3cde2')+box(8,81,90,17,'#a8b6d3');
  if(has('window'))svg+=box(1,5,27,46,'#98d7ed',3)+box(12,5,3,46,white)+box(1,26,27,3,white);
  if(has('shelf'))svg+=rep(4,i=>box(78+i*5,3,4,18,i%2?rose:ink))+box(75,21,25,4,ink);
  if(has('water'))svg+=box(11,93,77,5,'#8cd1ec',3);
  if(has('umbrella'))svg+=path('M20 22Q60 -18 99 22Z',rose)+path('M63 20V49');
  if(has('piano'))svg+=box(60,53,40,11,ink)+box(87,23,13,71,ink);
  function limb(d,c,w=6){return path(d,'none',ink,w+2)+path(d,'none',c,w)}
  const arms=limb(`M${bx} ${by}L${ax} ${ay}L${x-6} ${y}M${x+6} ${y}L${cx} ${cy}L${dx} ${dy}`,'#ffaeb6')+dot(bx,by,4,'#ffe2c9')+dot(dx,dy,4,'#ffe2c9');
  if(has('behind'))svg+=arms;
  svg+=limb(`M${l} ${m}L${j} ${k}L47 58H53L${n} ${o}L${p} ${q}`,white)+dot(l,m,4,ink)+dot(p,q,4,ink);
  svg+=limb(`M${x} ${y}L50 56`,'#ffaeb6',16)+path(has('swirl')?'M41 52L17 62Q46 78 83 57L59 52Z':'M41 53L34 64Q50 69 66 64L59 53Z','#7983b7');
  if(!has('behind'))svg+=arms;
  svg+=dot(X,Y,14,ink)+dot(X,Y+1,12,'#ffe6d1')+path(`M${X-13} ${Y}q1 -15 14 -13q13 1 13 14l-10 -6l-3 5l-6 -4Z`,'#8b6081');
  const gaze=has('look')?-4:has('piano')?4:0;
  svg+=dot(X+gaze-4,Y+2,1.6,ink)+dot(X+gaze+4,Y+2,1.6,ink)+path(`M${X+gaze-2} ${Y+6}q2 2 4 0`);
  if(has('peace'))svg+=path('M67 30L63 22M67 30L70 21','none',ink,2);
  if(has('wave'))svg+=path('M82 14q6 5 2 11M88 10q8 7 3 17','none',rose,2);
  if(has('petals'))svg+=prop(20,25,14,'🌸')+prop(81,19,16,'🌸');
  const items={book:[50,55,24,'📖'],gift:[50,54,25,'🎁'],camera:[50,38,24,'📷'],tea:[52,50,20,'☕'],flowers:[51,56,29,'💐'],mic:[62,44,18,'🎤'],guitar:[52,69,44,'🎸'],clip:[35,24,12,'🎀'],fan:[75,42,24,'🪭']};
  for(const t in items)if(has(t))svg+=prop(...items[t]);
 }else{
  const tones={night:['#37355e','#8b77b5','#494270'],blue:['#8abce8','#fff1d3','#658fb5'],mint:['#90d6cd','#fff8ce','#589991'],gold:['#ffc886','#fff0c1','#bf7553'],lilac:['#bc9fdb','#ffe4ea','#795492'],pink:['#f4b5cd','#ffe7d8','#9c7491'],peach:['#ffbd98','#ffefd6','#b76b65'],dusk:['#a077b4','#ffb77e','#674d86'],deep:['#163958','#359cbb','#173f65'],rain:['#7e92ac','#d4d5e8','#48597e']};
  const [sky,haze,shade]=tones[parts[0]],dark=has('night')||has('deep'),leaf=has('pink')?'#f49db8':'#6cad8a';
  bg=sky;
  svg=rep(18,i=>box(-50,6*i,200,6.2,haze+Math.round(i*13).toString(16).padStart(2,'0')))+dot(74,22,11,'#fff2bd');
  if(dark)svg+=rep(24,i=>dot((i*31)%148-24,(i*19)%52,1,'#fffcca'));
  svg+=path('M-40 74L9 40L28 56L65 32L103 60L140 39V110H-40Z',shade+'80','none');
  if(has('city')||has('train'))svg+=rep(10,i=>{let h=24+i*17%43,x=i*17-30;return box(x,h,16,75,shade)+rep(6,j=>box(x+3+j%2*6,h+4+Math.floor(j/2)*9,3,5,j%3?'#ffe1a2':'#ffffff66'))});
  if(has('sea'))svg+=box(-40,61,180,50,has('deep')?'#174869':'#559ebb')+rep(16,i=>box(i*47%149-27,62+i*13%42,6+i%6,1.4,'#ffffff86'));
  if(has('garden')||has('grass'))svg+=box(-40,74,180,40,dark?shade:'#97bb7d')+path('M47 74L15 110H88L57 74Z','#ffdfb6','none')+rep(6,i=>box(i*24-12,42,4,46,shade)+dot(i*24-10,38+i%3*8,17,dark?shade:leaf));
  if(has('room'))svg+=box(-38,0,180,8,shade)+rep(5,i=>box(i*32-16,5,4,70,shade))+box(-40,37,180,3,shade)+box(-40,70,180,45,shade)+box(8,78,84,7,'#f6c190',2);
  if(has('hall'))svg+=path('M-40 0H125L60 36H40ZM-40 105H125L60 66H40Z','#fff5e4','none')+box(36,35,28,32,shade);
  if(has('books')||has('potion'))svg+=rep(2,i=>rep(3,j=>box(i*100-24,j*23+28,46,4,shade)+rep(8,k=>box(i*100-22+k*5,j*23+11,4,17,[rose,white,'#75c9bb','#d39a53'][k%4]))));
  if(has('glass'))svg+=path('M1 90V46Q48 -17 99 46V90ZM24 90V35L50 16L76 35V90M50 16V90M2 46H98','#ffffff66',white,3);
  if(has('wisteria'))svg+=rep(23,i=>box(i*7-26,0,6,16+i*23%32,['#aa76cf','#e0bef8','#8456b0'][i%3],4));
  if(has('shrine'))svg+=path('M12 26H88M18 40H82M30 27L26 89M70 27L74 89','none','#c73735',7)+path('M6 21Q50 30 94 21','none',ink,5);
  if(has('bridge'))svg+=path('M-24 84Q50 25 124 84M-24 74Q50 15 124 74','none','#ad5949',5);
  if(has('fence'))svg+=box(-30,66,165,4,ink)+rep(13,i=>box(i*13-29,69,2,39,ink));
  if(has('lights')||has('bunting'))svg+=path('M-30 3Q50 48 130 3')+rep(10,i=>has('lights')?box(i*16-24,24-(i-4.5)**2,11,16,'#ff7752',5):prop(i*16-24,35-(i-4.5)**2,14,'🚩'));
  if(has('shop'))svg+=box(4,34,92,67,white)+box(12,52,76,44,shade)+rep(8,i=>box(2+i*12,30,12,22,i%2?white:rose,4));
  if(has('rain')||has('snow')||has('petals'))svg+=rep(48,i=>box(i*47%155-22,i*19%99,has('rain')?1:3,has('rain')?9:4,has('petals')?'#ff9dbb':'#ffffffaa',2));
  const motifs={coffee:'☕',palm:'🌴',books:'📚',piano:'🎹',curtain:'🎭',snow:'🏮',flowers:'🌷',train:'🚃',fish:'🐠',clock:'🕰️',rock:'🪨',pagoda:'🏯',dome:'🔭',tea:'🍵',ruins:'🏛️',desk:'🪑',gate:'🏫',easel:'🎨',hoop:'🏀',bed:'🛏️',bread:'🥐',guitar:'🎸',music:'🎺',ship:'⛵',console:'🖥️',neon:'🌃',potion:'⚗️',cloud:'☁️',castle:'🏰',mushroom:'🍄'};
  for(const t in motifs)if(has(t)&&!(t==='snow'&&has('train')))svg+=prop(50,84,has('flowers')?31:43,motifs[t]);
  if(has('flowers')||has('mushroom'))svg+=rep(6,i=>prop(i*24-10,102,18+i%3*3,has('flowers')?'🌼':'🍄'));
  if(has('cross'))svg+=box(42,32,16,42,'#df556e')+box(29,45,42,16,'#df556e');
 }
 const frame=el('div','sketch');frame.style.background=bg;
 frame.innerHTML=`<svg aria-hidden="true" viewBox="-25 0 150 108" stroke-linecap="round" stroke-linejoin="round">${svg}</svg>`;
 return frame
}
