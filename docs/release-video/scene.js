const previous=document.createElement('canvas');
previous.width=C.width;
previous.height=C.height;
function draw([start,kind,face,key], t) {
  const dt=t-start;
  const bg=g.createRadialGradient(540,1080,80,540,1080,1050);
  bg.addColorStop(0,'#10201a');
  bg.addColorStop(1,'#070a09');
  cx(0,0,1080,1920,bg);
  T('G R I N   /   '+data.tag,540,202,{a:'center',s:38,c:VERDE,b:true});
  const lines=words[key].split('|');
  lines.forEach((line,i)=>{
    let x=540-line.replaceAll('*','').length*56*.5859/2;
    if(x<34) throw Error(line);
    line.split('*').forEach((part,j)=>{
      T(part,x,442+(i-(lines.length-1)/2)*78,{s:56,b:true,c:j%2?VERDE:TEXTO});
      x+=part.length*56*.5859;
    });
  });
  const pct=cl((dt-.5)/5.4)*100;
  const rows={
    detect:[L('/apps',{c:AMBAR,b:true}),O([words.lookup,VERDE],[words.manual_apps,SUAVE]),L(words.local,{c:SUAVE})],
    choice:[L(words.found_profiles.replace('{0}',words.found),{c:VERDE}),L(words.optional_apps,{b:true}),O([words.enable_apps,VERDE],[words.skip,TEXTO])],
    labels:[L(words.track,{c:VERDE,b:true})],
    progress:[L('grin run -- HandBrakeCLI …',{c:SUAVE}),J('Aurora.mp4',pct,Math.floor(pct)+'%')],
    notice:[L('Blender',{c:SUAVE}),J('Aurora · 0240.png',null,words.done),L(words.finished,{c:VERDE,b:true})]
  };
  painel(t,60,710,{d:1,h:735,e:{face,aba:kind==='labels'?2:0,rows:rows[kind]}});
  if(kind==='choice') clique(dt,5.5,words.enable_apps);
  if(kind==='labels'){
    for(let i=0;i<142;i++){
      const h=6+35*Math.abs(Math.sin(i*1.72)*Math.cos(i*.134));
      cx(120+i*6,1140-h,4,h*2,TRILHO);
    }
    [words.sound,words.cut].forEach((label,i)=>{
      g.globalAlpha=ez((dt-1.7-i*2)/.65);
      const x=188+i*435;
      cx(x,1090,4,154,AMBAR);
      T(label,x+18,1220,{c:AMBAR});
      g.globalAlpha=1;
    });
  }
}
function foto(t){
  let i=data.scenes.findLastIndex(s=>s[0]<=t);
  const start=data.scenes[i][0];
  if(i && t-start<.8){
    draw(data.scenes[i-1],start);
    previous.getContext('2d').drawImage(C,0,0);
    draw(data.scenes[i],t);
    g.globalAlpha=1-ez((t-start)/.8);
    g.drawImage(previous,0,0);
    g.globalAlpha=1;
  }else draw(data.scenes[i],t);
  cx(60,1610,960,5,TRILHO);
  cx(60,1610,960*t/data.dur,5,VERDE);
  return C.toDataURL('image/jpeg',.96).slice(23);
}
