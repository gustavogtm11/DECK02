// mixer e call do Discord: um cartão por canal, com barra deslizante
let held=null;
function panel(root,kind,data){
  root.classList.add('panel');
  data=data||{items:[],error:'Carregando...'};
  if(kind=='discord'){root.classList.add('call');return callPanel(root,data,o=>fetch('/mix'+location.search,{method:'POST',headers:{'X-Deck':'1'},body:JSON.stringify({kind,...o})}))}
  root.classList.remove('call');
  const key=kind+data.items.map(i=>i.id).join('|')+data.error+data.admin+data.channel+JSON.stringify(data.me);
  const post=o=>fetch('/mix'+location.search,{method:'POST',headers:{'X-Deck':'1'},body:JSON.stringify({kind,...o})});
  const el=(tag,parent,cls,text)=>{const e=parent.appendChild(document.createElement(tag));if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
  const button=(parent,text,on,click)=>{const b=el('button',parent,on?'on':'',text);b.onclick=click;return b};
  if(root.dataset.key!==key){
    root.dataset.key=key;root.innerHTML='';held=null;
    if(kind=='discord'&&data.me){
      const bar=el('div',root,'bar-top');el('b',bar,'',data.channel);
      button(bar,data.me.mute?'Ativar meu microfone':'Mutar meu microfone',data.me.mute,()=>post({act:'me',mute:!data.me.mute}));
      button(bar,data.me.deaf?'Voltar a ouvir':'Ensurdecer',data.me.deaf,()=>post({act:'me',deaf:!data.me.deaf}));
      button(bar,'Sair da call',false,()=>{if(confirm('Sair da call?'))post({act:'leave'})});
    }
    if(data.error)el('p',root,'note',data.error);
    data.items.forEach(it=>{
      const c=el('div',root,'ch');c.dataset.id=it.id;
      const face=el(it.img?'img':'i',c,'face',it.img?null:it.name[0].toUpperCase());if(it.img)face.src=it.img;
      el('span',c,'name',it.name);el('b',c,'pct');
      const r=el('input',c,'');r.type='range';r.min=0;r.max=it.max||100;let last=0;
      const send=()=>{last=Date.now();post({id:it.id,volume:+r.value})};
      r.onpointerdown=e=>{e.stopPropagation();held=c};r.onpointerup=r.onpointercancel=e=>{e.stopPropagation();setTimeout(()=>held=null,900)};
      r.oninput=()=>{held=c;show(c,+r.value);if(Date.now()-last>80)send()};r.onchange=()=>{send();setTimeout(()=>held=null,900)};
      const acts=el('div',c,'acts');
      button(acts,'Mudo',false,()=>{c.it.mute=!c.it.mute;paint(c,c.it);post({id:it.id,mute:c.it.mute})}).className='m1';
      if(kind=='discord'&&data.admin){
        button(acts,it.smute?'Liberar voz':'Silenciar para todos',it.smute,()=>post({id:it.id,act:'smute',on:!c.it.smute}));
        button(acts,it.sdeaf?'Liberar áudio':'Ensurdecer',it.sdeaf,()=>post({id:it.id,act:'sdeaf',on:!c.it.sdeaf}));
        button(acts,'Desconectar',false,()=>{if(confirm('Desconectar '+it.name+' da call?'))post({id:it.id,act:'kick'})}).className='danger';
      }
    });
  }
  root.querySelectorAll('.ch').forEach((c,i)=>{if(c!==held)paint(c,data.items[i]);else c.it=data.items[i]});
}
function show(c,v){
  const r=c.querySelector('input');c.querySelector('.pct').textContent=v+'%';
  r.style.setProperty('--p',v/r.max*100+'%');
}
function paint(c,it){
  c.it=it;c.classList.toggle('muted',it.mute);c.querySelector('input').value=it.volume;show(c,it.volume);
  const b=c.querySelector('.m1');b.textContent=it.mute?'Mudo':'Com som';
}
