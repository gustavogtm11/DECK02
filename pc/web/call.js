// todos os canais de voz: arraste para mover, toque e segure para moderar
let busy=false,callData=null;
function callPanel(root,d,post){
  callData=d;
  if(busy)return;
  const key=JSON.stringify([d.error,d.guilds,d.guild,d.me,d.admin,d.rooms]);
  if(root.dataset.key===key)return;
  root.dataset.key=key;root.innerHTML='';
  const el=(tag,parent,cls,text)=>{const e=parent.appendChild(document.createElement(tag));if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
  const bar=el('div',root,'bar-top');
  if(d.guilds?.length){
    const s=el('select',bar);d.guilds.forEach(g=>el('option',s,'',g.name).value=g.id);s.value=d.guild;
    s.onchange=()=>post({act:'guild',id:s.value});s.onpointerdown=e=>e.stopPropagation();
  }
  if(d.me){
    el('button',bar,d.me.mute?'on':'',d.me.mute?'Microfone mutado':'Microfone').onclick=()=>post({act:'me',mute:!d.me.mute});
    el('button',bar,d.me.deaf?'on':'',d.me.deaf?'Ensurdecido':'Áudio').onclick=()=>post({act:'me',deaf:!d.me.deaf});
    el('button',bar,'','Sair da call').onclick=()=>{if(confirm('Sair da call?'))post({act:'leave'})};
  }
  if(d.error)el('p',root,'note',d.error);
  (d.rooms||[]).forEach(room=>{
    const box=el('div',root,'room');box.dataset.id=room.id;el('h4',box,'',room.name+(room.users.length?' ('+room.users.length+')':''));
    room.users.forEach(u=>person(el('div',box,'who'+(u.smute||u.mute?' muted':'')),u,post,el));
  });
}
function person(c,u,post,el){
  const face=el(u.img?'img':'i',c,'face',u.img?null:u.name[0].toUpperCase());if(u.img){face.src=u.img;face.draggable=false}
  el('span',c,'name',u.name+(u.self?' (você)':''));const pct=el('b',c,'pct',u.self?'':u.volume+'%');
  if(!u.self){
    const r=el('input',c);r.type='range';r.max=200;r.value=u.volume;r.style.setProperty('--p',u.volume/2+'%');let last=0;
    const send=()=>{last=Date.now();post({id:u.id,volume:+r.value})};
    r.onpointerdown=e=>{e.stopPropagation();busy=true};r.onpointerup=r.onpointercancel=e=>{e.stopPropagation();setTimeout(()=>busy=false,900)};
    r.oninput=()=>{busy=true;pct.textContent=r.value+'%';r.style.setProperty('--p',r.value/2+'%');if(Date.now()-last>100)send()};
    r.onchange=()=>{send();setTimeout(()=>busy=false,900)};
  }
  c.oncontextmenu=e=>e.preventDefault();
  c.onpointerdown=e=>{
    e.stopPropagation();if(e.target.tagName=='INPUT')return;
    busy=true;let ghost=null;const x=e.clientX,y=e.clientY;
    c.setPointerCapture(e.pointerId);
    let timer=setTimeout(()=>{timer=null;end();menu(u,post)},550);
    const end=()=>{clearTimeout(timer);ghost?.remove();busy=false;c.onpointermove=c.onpointerup=c.onpointercancel=null};
    c.onpointermove=m=>{
      if(!ghost){if(Math.hypot(m.clientX-x,m.clientY-y)<12)return;clearTimeout(timer);ghost=document.body.appendChild(el('div',document.body,'ghost',u.name))}
      ghost.style.left=m.clientX+'px';ghost.style.top=m.clientY+'px';
    };
    c.onpointerup=m=>{
      m.stopPropagation();
      const to=ghost&&document.elementFromPoint(m.clientX,m.clientY)?.closest('.room'),from=c.closest('.room');end();
      if(to&&to!==from)post({act:'move',id:u.id,channel:to.dataset.id});
    };
    c.onpointercancel=end;
  };
}
function menu(u,post){
  busy=true;navigator.vibrate?.(30);
  const back=document.body.appendChild(document.createElement('div'));back.className='sheet';
  const box=back.appendChild(document.createElement('div'));
  const close=()=>{back.remove();busy=false};
  const title=t=>box.appendChild(document.createElement('h4')).textContent=t;
  const add=(text,act,ask,cls)=>{const b=box.appendChild(document.createElement('button'));b.textContent=text;if(cls)b.className=cls;
    b.onclick=()=>{if(ask&&!confirm(ask+' '+u.name+'?'))return;post({id:u.id,...act});close()}};
  back.onpointerdown=back.onpointerup=e=>e.stopPropagation();
  setTimeout(()=>back.onclick=e=>{if(e.target===back)close()},400);
  title(u.name);
  if(!callData.admin){title('Configure o bot no PC para moderar.')}
  else{
    add(u.smute?'Liberar voz':'Silenciar no servidor',{act:'smute',on:!u.smute});
    add(u.sdeaf?'Liberar áudio':'Ensurdecer no servidor',{act:'sdeaf',on:!u.sdeaf});
    add('Desconectar da call',{act:'kick'},'Desconectar');
    title('Castigo');
    [['1 min',60],['5 min',300],['10 min',600],['1 hora',3600],['1 dia',86400],['1 semana',604800]].forEach(([t,s])=>add(t,{act:'timeout',seconds:s},'Dar castigo de '+t+' em'));
    add('Tirar castigo',{act:'timeout',seconds:0});
    title('Servidor');
    add('Expulsar',{act:'expel'},'Expulsar do servidor','danger');
    add('Banir',{act:'ban'},'BANIR do servidor','danger');
  }
  const b=box.appendChild(document.createElement('button'));b.textContent='Fechar';b.onclick=close;
}
