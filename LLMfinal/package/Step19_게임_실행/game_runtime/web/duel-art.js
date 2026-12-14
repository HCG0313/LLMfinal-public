'use strict';
// Original code-drawn pixel game assets, not edited raster images.
window.DuelArt=(()=>{
  let canvas=null,state=null,frame=0,last=0;
  const rect=(c,x,y,w,h,color)=>{c.fillStyle=color;c.fillRect(x,y,w,h);};
  function person(c,x,y,shadow=false,f=0){
    if(shadow){rect(c,x+7,y+1,14,5,'#77717e');rect(c,x+4,y+5,20,15,'#2a2732');rect(c,x+7,y+9,14,10,'#080c0c');rect(c,x+9,y+12,3,2,'#c5b5d6');rect(c,x+17,y+12,3,2,'#c5b5d6');rect(c,x+2,y+20,24,16,'#24232d');rect(c,x+6,y+34,8,4,'#15171c');rect(c,x+17,y+34,8,4,'#15171c');rect(c,x+1,y+21,3,10,'#77717e');}
    else{rect(c,x+6,y+2,17,6,'#dedad0');rect(c,x+4,y+7,22,8,'#dedad0');rect(c,x+7,y+7,16,13,'#d5ac85');rect(c,x+6,y+11,8,5,'#252c28');rect(c,x+17,y+11,8,5,'#252c28');rect(c,x+9,y+12,3,2,'#cce4db');rect(c,x+19,y+12,3,2,'#cce4db');rect(c,x+14,y+12,3,1,'#252c28');rect(c,x+12,y+18,7,1,'#9e755c');rect(c,x+3,y+22,25,13,'#6c7a64');rect(c,x+11,y+21,10,10,'#e2d8bd');rect(c,x+15,y+24,3,8,'#9d695d');rect(c,x+6,y+35,7,3,'#292e29');rect(c,x+20,y+35,7,3,'#292e29');rect(c,x+25,y+25+(f%2),4,7,'#d5ac85');}
  }
  function portraits(){
    document.querySelectorAll('[data-portrait]').forEach(el=>{
      const c=el.getContext('2d');c.clearRect(0,0,el.width,el.height);c.imageSmoothingEnabled=false;
      c.save();c.scale(el.width/32,el.height/40);
      if(el.width>32){
        rect(c,0,0,32,40,el.dataset.portrait==='shadow'?'#20202a':'#25372b');
        for(let y=3;y<40;y+=9)rect(c,0,y,32,1,el.dataset.portrait==='shadow'?'#34313c':'#3c5140');
      }
      person(c,1,0,el.dataset.portrait==='shadow',frame);c.restore();
      const pixels=c.getImageData(0,0,el.width,el.height).data,colors=new Set();
      for(let i=0;i<pixels.length;i+=4)colors.add(`${pixels[i]},${pixels[i+1]},${pixels[i+2]},${pixels[i+3]}`);
      el.dataset.pixelColors=colors.size;el.dataset.animationFrame=frame;
    });
  }
  function room(){
    if(!canvas?.isConnected)return;const c=canvas.getContext('2d');c.imageSmoothingEnabled=false;
    rect(c,0,0,480,134,'#25382c');rect(c,0,95,480,39,'#29332b');
    for(let x=0;x<480;x+=32)rect(c,x,97,1,37,'#39473b');
    rect(c,165,6,160,76,'#111e18');rect(c,170,11,150,65,'#47665b');
    for(let i=0;i<12;i++){let h=10+(i*17)%40;rect(c,173+i*12,76-h,10,h,'#263e33');rect(c,177+i*12,79-h,2,3,i%3===frame%3?'#dfca8f':'#829a83');}
    rect(c,242,10,3,69,'#8d9f80');rect(c,170,42,150,3,'#8d9f80');
    rect(c,14,12,109,72,'#333d2b');
    for(let y=16;y<79;y+=21){for(let x=20;x<112;x+=9)rect(c,x,y,6,17,['#a6ac79','#678b77','#aa896a','#5c7470'][(x+y)%4]);rect(c,15,y+17,108,4,'#9d946b');}
    rect(c,348,11,115,65,'#111b16');rect(c,352,15,107,54,'#1a2820');
    for(let i=0;i<13;i++){const h=5+(i*7+state.day*3)%28;rect(c,358+i*7,60-h,4,h,i%3?'#66b493':'#cd7b7f');}
    person(c,144,64,false,frame);person(c,312,64,true,frame);
    rect(c,123,95,220,7,'#a69a70');rect(c,130,102,9,29,'#5f6950');rect(c,325,102,9,29,'#5f6950');
    rect(c,203,76,46,24,'#111a15');rect(c,207,79,38,17,'#688c75');rect(c,223,100,6,5,'#646f59');
    rect(c,265,89,13,10,'#cebd87');rect(c,278,91,3,5,'#cebd87');
    rect(c,404,83,25,10,'#7e8e58');rect(c,413,68,7,19,'#648763');rect(c,403,69,13,7,'#799c6d');rect(c,418,62,14,7,'#799c6d');rect(c,407,94,19,20,'#9a9371');
    canvas.dataset.animationFrame=frame;canvas.dataset.pixelColors=new Set(Array.from(c.getImageData(0,0,480,134).data).filter((_,i)=>i%4!==3)).size;
  }
  function animate(t){if(t-last>450){last=t;if(!matchMedia('(prefers-reduced-motion: reduce)').matches)frame++;room();portraits();}requestAnimationFrame(animate);}
  requestAnimationFrame(animate);
  return {paint(s){state=s;canvas=document.querySelector('#duel-studio');room();portraits();}};
})();
