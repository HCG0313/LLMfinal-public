/* Original pixel art drawn for this game, not copied from the reference site. */
(()=>{
 const scene=document.getElementById('scene'),ctx=scene.getContext('2d');
 let current={scene:'rain',history:[100,98,101,94,87,90,81,75]},last=0;
 const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
 function rect(c,x,y,w,h,color){c.fillStyle=color;c.fillRect(Math.round(x),Math.round(y),w,h)}
 function person(c,x,y,mentor=false,frame=0){
  const skin=mentor?'#d8b69a':'#bd9473',hair=mentor?'#d8dfd4':'#29332e';
  rect(c,x+5,y,15,3,hair);rect(c,x+2,y+3,21,11,hair);rect(c,x+5,y+5,15,14,skin);
  rect(c,x+5,y+5,15,3,hair);rect(c,x+3,y+6,3,8,hair);rect(c,x+19,y+6,3,8,hair);
  rect(c,x+7,y+11,3,2,'#292b2b');rect(c,x+15,y+11,3,2,'#292b2b');
  if(mentor){rect(c,x+6,y+10,5,5,'#45534d');rect(c,x+14,y+10,5,5,'#45534d');rect(c,x+10,y+11,5,1,'#45534d');rect(c,x+7,y+11,3,2,'#b6cbb8');rect(c,x+15,y+11,3,2,'#b6cbb8')}
  if(frame%12===11){rect(c,x+7,y+11,3,2,skin);rect(c,x+15,y+11,3,2,skin)}
  rect(c,x+10,y+16,5,1,'#8c6659');rect(c,x+9,y+19,7,3,skin);
  rect(c,x+3,y+22,20,17,mentor?'#73857b':'#5a9679');
  rect(c,x+11,y+22,4,13,'#e8ead9');if(mentor)rect(c,x+12,y+24,2,8,'#bd6f83');
  rect(c,x,y+24,4,13,mentor?'#64796c':'#4d8168');rect(c,x+22,y+24,4,13,mentor?'#64796c':'#4d8168');
  rect(c,x,y+35,4,5,skin);rect(c,x+22,y+35,4,5,skin);
  rect(c,x+5,y+39,7,9,'#34433d');rect(c,x+15,y+39,7,9,'#34433d');
  rect(c,x+4,y+47,8,3,'#202c29');rect(c,x+15,y+47,9,3,'#202c29');
 }
 function portrait(canvas,mentor){const c=canvas.getContext('2d');c.imageSmoothingEnabled=false;
  c.fillStyle=mentor?'#3d4c3e':'#30493e';c.fillRect(0,0,canvas.width,canvas.height);
  c.save();const scale=canvas.width/32;c.scale(scale,scale);person(c,3,5,mentor);c.restore();}
 function plant(x,y){rect(ctx,x,y,13,16,'#a4797e');rect(ctx,x+2,y+2,9,13,'#805969');rect(ctx,x+5,y-19,3,20,'#5e9764');
  rect(ctx,x-5,y-14,12,6,'#638f65');rect(ctx,x+7,y-23,11,7,'#79aa74');rect(ctx,x-3,y-28,10,6,'#88b97c');rect(ctx,x+9,y-9,11,5,'#548f67');}
 function draw(time){
  const frame=Math.floor(time/450),night=current.scene==='night',evening=current.scene==='evening',rain=current.scene==='rain';
  ctx.imageSmoothingEnabled=false;
  rect(ctx,0,0,480,240,'#4b5150');rect(ctx,0,0,480,8,'#343f3b');rect(ctx,0,165,480,75,'#414a4a');
  for(let y=174;y<240;y+=18){rect(ctx,0,y,480,1,'#303d3c');for(let x=(y%36?0:40);x<480;x+=86)rect(ctx,x,y,1,18,'#303d3c')}
  rect(ctx,0,159,480,7,'#213a31');
  rect(ctx,237,17,224,126,'#203c37');rect(ctx,242,22,214,115,night?'#1d2b39':evening?'#727578':rain?'#526f77':'#7eabb0');
  if(!night&&!rain){rect(ctx,410,34,13,13,evening?'#edba87':'#d5d9b4');rect(ctx,265+(frame%4),39,43,5,'#b2c1b2');rect(ctx,271+(frame%4),35,29,5,'#b2c1b2');rect(ctx,350,47,36,5,'#a4bdb0')}
  const buildings=[[247,75,27,62],[276,53,23,84],[304,91,35,46],[345,65,29,72],[380,83,27,54],[414,57,34,80]];
  for(let i=0;i<buildings.length;i++){const [x,y,w,h]=buildings[i];rect(ctx,x,y,w,h,night?'#273c41':'#466667');rect(ctx,x+2,y+3,w-4,2,'#6c8880');
   for(let yy=y+9;yy<135;yy+=11)for(let xx=x+5;xx<x+w-3;xx+=9)rect(ctx,xx,yy,3,5,(xx+yy+i)%3===0?'#d5bd7a':'#577f7c')}
  rect(ctx,242,128,214,9,'#3d6157');rect(ctx,342,20,4,117,'#263f35');rect(ctx,242,76,214,4,'#263f35');
  if(rain)for(let i=0;i<24;i++){const x=245+(i*17)%207,y=24+(i*19+frame*7)%105;rect(ctx,x,y,1,6,'#9bb4b4')}
  rect(ctx,236,137,226,7,'#748777');rect(ctx,234,144,230,4,'#253c32');
  rect(ctx,14,17,145,121,'#273d31');rect(ctx,18,21,137,112,'#344d37');
  for(let shelf=0;shelf<3;shelf++){
   const y=25+shelf*34;for(let i=0;i<14;i++){const x=23+i*9,h=18+(i*7+shelf*3)%11;
    const colors=['#9cac86','#c08b8e','#b9bc9a','#5f8f8c','#c7ac78','#809b86'];rect(ctx,x,y+28-h,6,h,colors[(i+shelf)%6]);rect(ctx,x+1,y+31-h,4,1,'#d6d5b2');}
   rect(ctx,17,y+29,139,5,'#8a8a65');}
  rect(ctx,81,21,4,112,'#263b2e');rect(ctx,21,137,130,7,'#213b30');
  rect(ctx,174,23,45,49,'#273e32');rect(ctx,177,26,39,43,'#435c47');
  ctx.font='8px monospace';ctx.fillStyle='#b9cba7';ctx.fillText('THINK',181,43);ctx.fillStyle='#d8bc7a';ctx.fillText('FIRST',181,56);
  rect(ctx,190,89,25,6,'#334d3b');rect(ctx,186,95,34,43,'#263b31');
  person(ctx,190,93+(frame%4===0&&!reduced?1:0),true,frame);
  rect(ctx,158,151,214,10,'#b3ad8b');rect(ctx,158,161,214,6,'#727f64');rect(ctx,166,167,197,29,'#5b6c55');
  rect(ctx,168,196,10,33,'#253d32');rect(ctx,351,196,10,33,'#253d32');rect(ctx,171,177,105,3,'#475d48');
  rect(ctx,284,172,72,18,'#6e7c62');rect(ctx,315,178,8,3,'#c5c0a1');
  rect(ctx,244,114,52,33,'#1b2e27');rect(ctx,247,117,46,26,'#304e42');rect(ctx,266,146,8,5,'#263f34');rect(ctx,257,150,25,2,'#243c32');
  const vals=current.history||[100,90,85,75],min=Math.min(...vals),max=Math.max(...vals);ctx.strokeStyle='#b5d8a4';ctx.lineWidth=1;ctx.beginPath();
  vals.forEach((v,i)=>{const x=250+i*39/(vals.length-1),y=139-(v-min)*17/(max-min||1);i?ctx.lineTo(Math.round(x),Math.round(y)):ctx.moveTo(Math.round(x),Math.round(y))});ctx.stroke();
  rect(ctx,188,143,27,5,'#e0ddbe');rect(ctx,193,138,26,5,'#b8c8ad');rect(ctx,220,149,19,2,'#34483a');
  rect(ctx,313,140,11,10,'#ddd9bd');rect(ctx,324,142,3,5,'#c0bea0');rect(ctx,315,139,7,2,'#5d6b50');
  rect(ctx,18,162,103,34,'#997b86');rect(ctx,22,154,95,17,'#ae8d95');rect(ctx,12,171,12,28,'#806573');rect(ctx,114,171,12,28,'#806573');
  rect(ctx,24,174,42,17,'#b7959d');rect(ctx,69,174,43,17,'#a98a94');rect(ctx,23,196,5,10,'#213b30');rect(ctx,109,196,5,10,'#213b30');
  rect(ctx,353,186,33,7,'#4b6255');rect(ctx,357,193,6,22,'#2b4239');rect(ctx,378,193,5,22,'#2b4239');
  person(ctx,345,145+(frame%4===2&&!reduced?1:0),false,frame);
  plant(428,187);plant(136,158);
  rect(ctx,413,208,37,3,'#213c32');rect(ctx,25,220,74,2,'#688473');
  rect(ctx,32,215,7,5,'#c69c9e');rect(ctx,44,215,7,5,'#adbf98');rect(ctx,56,215,7,5,'#d2bf8c');
  scene.dataset.animationFrame=String(frame);
  if(!scene.dataset.pixelColors){
   const data=ctx.getImageData(0,0,480,240).data,colors=new Set();
   for(let i=0;i<data.length;i+=16)colors.add(data[i]+','+data[i+1]+','+data[i+2]);
   scene.dataset.pixelColors=String(colors.size);
  }
 }
 function animate(t){if(t-last>180){draw(t);last=t}if(!reduced)requestAnimationFrame(animate)}
 portrait(document.getElementById('playerPortrait'),false);portrait(document.getElementById('mentorPortrait'),true);
 window.GameArt={set(data){current=data;draw(performance.now())}};draw(0);if(!reduced)requestAnimationFrame(animate);
})();
