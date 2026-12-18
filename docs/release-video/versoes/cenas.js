// Cenas das versões do GRIN. Carregado depois de ../cena.html, que já define
// T, cx, S, painel, rato e as cores. Tudo é função do tempo. Projetos fictícios.
// Nomes próprios (drawV, fotoV, prevV) para não colidir com ../scene.js.
const prevV=document.createElement('canvas');
prevV.width=C.width;
prevV.height=C.height;
const COR={v:VERDE,a:AMBAR,s:SUAVE,t:TEXTO};
const X0=60,Y0=690,PH=860,LIM=W-2*DX;

// Texto: "@chave" vem de words; o resto é literal (comandos, nomes de arquivo).
const tx=s=>{
  if(typeof s!=='string') throw Error('Texto inválido: '+JSON.stringify(s));
  if(s[0]!=='@') return s;
  const v=words[s.slice(1)];
  if(v==null) throw Error('Falta a chave '+s);
  return v;
};

// Linha com trechos *verdes*. Dá erro se passar da borda do painel.
function linha(s,x,y,{c=TEXTO,b=false,sz=F,hl=VERDE}={}){
  g.font=`${b?700:400} ${sz}px CM`;
  const w=g.measureText(s.replaceAll('*','')).width;
  if(x+w>LIM) throw Error('Linha larga demais: '+s);
  s.split('*').forEach((p,j)=>{
    T(p,x,y,{c:j%2?hl:c,b,s:sz});
    g.font=`${b?700:400} ${sz}px CM`;
    x+=g.measureText(p).width;
  });
}

// Alfa de entrada: some até "at", sobe em 0,45 s e fica.
const entra=(dt,at=0)=>out((dt-at)/.45);

function valor(r,dt){
  if(!r.p) return null;
  const [a,b]=r.p;
  return cl((dt-a)/(b-a))*100;
}

function rotulo(r,p){
  if(r.f==='pct') return Math.floor(p)+'%';
  if(r.f==='gb') return (r.max*p/100).toFixed(1).replace('.',words.dec)+' GB';
  return tx(r.f);
}

// Linha do tempo: barra, cabeça de leitura opcional, marcadores e faixas.
function linhaTempo(r,y,dt){
  const x=3*DX,w=W-6*DX,h=34;
  cx(x,y+18,w,h,CAMPO,BORDA);
  for(let i=0;i<=r.dur;i+=r.tick||1){
    const xi=x+w*i/r.dur, alto=i%(r.big||5)===0;
    cx(xi,y+18+h-(alto?14:7),2,alto?14:7,TRILHO);
  }
  (r.bands||[]).forEach(b=>{
    g.globalAlpha=entra(dt,b.at)*.85;
    cx(x+w*b.x0/r.dur,y+20,Math.max(6,w*(b.x1-b.x0)/r.dur),h-4,COR[b.c||'a']);
    g.globalAlpha=1;
  });
  if(r.play){
    const [a,b]=r.play,k=cl((dt-a)/(b-a));
    cx(x+w*k-1,y+10,3,h+16,TEXTO);
  }
  (r.marks||[]).forEach(m=>{
    g.globalAlpha=entra(dt,m.at);
    const xm=x+w*m.t/r.dur;
    cx(xm-2,y+4,5,h+28,COR[m.c||'a']);
    g.beginPath();g.moveTo(xm-11,y+2);g.lineTo(xm+12,y+2);g.lineTo(xm,y+16);g.closePath();
    g.fillStyle=COR[m.c||'a'];g.fill();
    g.globalAlpha=1;
  });
}

// Painel do sapo com linhas que entram no tempo de cada uma.
function painelV(e,dt){
  g.save();g.translate(X0,Y0);
  cx(0,0,W,PH,BG,BORDA,2.4);
  g.beginPath();g.rect(0,0,W,PH);g.clip();
  S[e.face].forEach((l,i)=>T(l,3*DX,(1.25+i)*DY,{c:VERDE}));
  const k=e.cart?.5*DY:0;
  T('G R I N',21*DX,1.55*DY-k,{c:VERDE,b:1});
  T(e.hora||'14:32',21*DX,3.25*DY-k,{s:62,b:1});
  if(e.cart) T(tx(e.cart),21*DX,4.65*DY,{c:SUAVE});
  T('[-]',W-3.5*DX,1.25*DY,{c:SUAVE,a:'center'});
  let y=5.5*DY;
  const wa=(W-4*DX)/3;
  [words.now,words.project,words.review].forEach((n,i)=>{
    const on=i===(e.aba||0),x=2*DX+i*wa;
    if(on){cx(x,y,wa,H,ATIVO);cx(x,y+H-4,wa,4,VERDE)}
    T(n,x+wa/2,y+H/2,{a:'center',c:on?VERDE:SUAVE,b:on});
  });
  y+=H+.35*DY;
  for(const r of e.rows||[]){
    const hr=r.tl?H*1.15:(r.sz?H*.82:H);
    g.globalAlpha=entra(dt,r.at||0);
    const x=(3+(r.ind||0))*DX, ym=y+hr/2;
    if(r.op){
      let xo=2*DX;
      for(const [n0,c] of r.op){
        const n=tx(n0);
        g.font=`400 ${F}px CM`;
        const w=g.measureText(n).width+2*DX;
        if(xo+w>LIM) throw Error('Opções largas demais: '+n);
        cx(xo,y+4,w,H-8,CAMPO,BORDA);
        T(n,xo+DX,ym,{c:COR[c||'t']});
        pos[n]=[X0+xo+w/2,Y0+ym];
        xo+=w+DX;
      }
    }else if(r.job){
      const p=valor(r,dt);
      cx(2*DX,y+2,W-4*DX,H-4,CAMPO);
      if(p!=null) cx(2*DX,y+H-7,(W-4*DX)*p/100,5,VERDE);
      linha(tx(r.job),3*DX,ym,{c:VERDE,b:true});
      T(rotulo(r,p??100),W-3*DX,ym,{c:VERDE,a:'right'});
    }else if(r.tl){
      linhaTempo(r.tl,y,dt);
    }else if(r.chk!=null){
      const feito=r.done!=null&&dt>=r.done;
      const m=feito?'x':(r.m||' ');
      linha(`[${m}] `+tx(r.chk),x,ym,{c:feito?VERDE:COR[r.c||'t'],sz:r.sz||F});
    }else if(r.typ){
      const s=tx(r.typ),[a,cps]=r.at2||[r.at||0,16];
      const n=Math.max(0,Math.min(s.length,Math.floor((dt-a)*cps)));
      g.globalAlpha=1;
      if(dt>=(r.at||0)) linha(s.slice(0,n),x,ym,{c:COR[r.c||'s'],sz:r.sz||F});
    }else if(r.t!=null){
      linha(tx(r.t),x,ym,{c:COR[r.c||'t'],b:!!r.b,sz:r.sz||F});
    }
    y+=hr;
  }
  g.globalAlpha=1;
  if(y>PH-2.7*DY) throw Error('Linhas demais no painel');
  y=PH-2.6*DY;
  cx(2*DX,y,W-4*DX,2.2*DY,CAMPO,BORDA);
  T('grin>',3*DX,y+1.1*DY,{c:VERDE,b:1});
  T('/',W-4*DX,y+1.1*DY,{b:1,c:SUAVE,a:'center'});
  g.restore();
}

function drawV(sc,t){
  const dt=t-sc.at;
  const bg=g.createRadialGradient(540,1080,80,540,1080,1050);
  bg.addColorStop(0,'#10201a');
  bg.addColorStop(1,'#070a09');
  cx(0,0,1080,1920,bg);
  T('G R I N   /   '+data.tag,540,202,{a:'center',s:38,c:VERDE,b:true});
  if(data.selo) T(tx(data.selo),540,262,{a:'center',s:30,c:AMBAR,b:true});
  const lines=tx(sc.cap).split('|');
  if(lines.length>3) throw Error('Legenda com mais de 3 linhas: '+sc.cap);
  lines.forEach((line,i)=>{
    const n=line.replaceAll('*','').length;
    if(n>30) throw Error('Legenda com mais de 30 caracteres: '+line);
    let x=540-n*56*.5859/2;
    line.split('*').forEach((part,j)=>{
      T(part,x,442+(i-(lines.length-1)/2)*78,{s:56,b:true,c:j%2?VERDE:TEXTO});
      x+=part.length*56*.5859;
    });
  });
  painelV(sc,dt);
  if(sc.click) clique(dt,sc.click[1],tx(sc.click[0]));
}

function fotoV(t){
  const sc=data.scenes;
  const i=sc.findLastIndex(s=>s.at<=t);
  const start=sc[i].at;
  if(i&&t-start<.8){
    drawV(sc[i-1],start);
    prevV.getContext('2d').drawImage(C,0,0);
    drawV(sc[i],t);
    g.globalAlpha=1-ez((t-start)/.8);
    g.drawImage(prevV,0,0);
    g.globalAlpha=1;
  }else drawV(sc[i],t);
  cx(60,1610,960,5,TRILHO);
  cx(60,1610,960*t/data.dur,5,VERDE);
  return C.toDataURL('image/jpeg',.96).slice(23);
}
