// aviso no meio da tela que some sozinho
function toast(text){
  const n=document.body.appendChild(document.createElement('div'));n.className='toast';n.textContent=text;
  setTimeout(()=>{n.classList.add('out');setTimeout(()=>n.remove(),400)},3000);
}
const THEMES={
  'Militar':['#20231a','#4a5032','#14160e','#f2a900','#f1ead2','0','0px'],
  'Cyberpunk':['#0d0221','#3a0f5c','#160833','#fcee0a','#05d9e8','0','8px'],
  'Neon':['#05050f','#101033','#08081c','#ff2bd6','#e8f7ff','14px','14px'],
  'Tecnológico':['#07131f','#10304a','#0b1d2e','#22d3ee','#e2f4ff','10px','5px'],
  'Matrix':['#000000','#06220f','#020d06','#39ff6a','#c9ffd8','2px','8px'],
  'Gamer vermelho':['#101012','#2a1216','#18181c','#ff3b3b','#f4f4f5','6px','6px'],
  'Gelo':['#e8f1f8','#ffffff','#ffffff','#0a6ed1','#10273d','12px','0px']};
const AUTO={"windows+d":["monitor","computing"],"windows+e":["folder-open","open-folder"],"ctrl+shift+esc":["chart-line","radar-sweep"],"windows+shift+s":["camera","binoculars"],"windows+v":["clipboard-text","scroll-unfurled"],"alt+tab":["swap-horizontal","cycle"],"windows+tab":["view-grid","cube"],"alt+f4":["close-thick","skull-crossed-bones"],"ctrl+c":["content-copy","duality-mask"],"ctrl+v":["content-paste","stamper"],"ctrl+z":["undo","backward-time"],"ms-settings:":["cog","cog"],"calc.exe":["calculator","abacus"],"notepad.exe":["note-edit","notebook"],"":["lock","padlock"],"play/pause media":["play-pause","play-button"],"next track":["skip-next","next-button"],"previous track":["skip-previous","previous-button"],"volume up":["volume-plus","speaker"],"volume down":["volume-minus","speaker"],"volume mute":["volume-off","speaker-off"],"windows+g":["controller","gamepad"],"windows+alt+r":["record-rec","film-projector"],"windows+alt+g":["rewind-30","backward-time"],"shift+tab":["layers","stack"],"f12":["camera","photo-camera"],"alt+z":["application-outline","eyeball"],"alt+f9":["record-circle","film-strip"],"alt+f10":["content-save","save"],"alt+enter":["fullscreen","expand"],"ToggleRecord":["record-circle","film-projector"],"ToggleRecordPause":["pause-circle","pause-button"],"StartRecord":["record","film-strip"],"StopRecord":["stop-circle","cancel"],"ToggleStream":["broadcast","radar-dish"],"StartStream":["access-point","radio-tower"],"StopStream":["access-point-off","cancel"],"ToggleVirtualCam":["webcam","cctv-camera"],"ToggleReplayBuffer":["history","backward-time"],"SaveReplayBuffer":["content-save","save"],"ctrl+alt+shift+1":["microphone-off","microphone"],"ctrl+alt+shift+2":["headphones-off","headphones"],"ctrl+alt+shift+3":["phone-hangup","exit-door"],"ctrl+alt+shift+4":["account-voice","megaphone"],"ctrl+alt+shift+5":["incognito","hood"],"ctrl+alt+shift+6":["layers","stack"],"ctrl+alt+shift+7":["layers-off","padlock"],"ctrl+alt+shift+8":["forum","radio-tower"],"ctrl+enter":["phone","phone"],"esc":["phone-off","cancel"],"ctrl+k":["magnify","magnifying-glass"]};
const MIL={"windows+d":"game-icons/crosshair","alt+f4":"game-icons/grenade","windows+shift+s":"game-icons/binoculars","ctrl+shift+esc":"game-icons/radar-sweep","ToggleStream":"game-icons/radar-dish"};
let THEME='Militar',NOTEXT=false;
function iconOf(it){
  if(it.icon!==undefined)return it.icon;
  if(it.action=='optimize')return 'mdi/broom';
  const v=it.value||'';
  if(THEME=='Militar'&&MIL[v])return MIL[v];
  const pair=it.action=='mute'?(v=='mic'?['microphone-off','microphone']:['volume-off','speaker-off']):AUTO[v]||(v.startsWith('SetCurrentProgramScene')?['movie-open','clapperboard']:v.startsWith('ToggleInputMute')?['microphone-off','microphone']:
    it.action=='app'?['application','computing']:v.startsWith('http')?['web','world']:['gesture-tap','click']);
  return['Militar','Cyberpunk','Matrix','Gamer vermelho'].includes(THEME)?'game-icons/'+pair[1]:'mdi/'+pair[0];
}
function applyTheme(root,name,notext){
  THEME=name||'Militar';NOTEXT=!!notext;
  const t=THEMES[name]||THEMES['Militar'];
  ['bg','tile','mon','accent','text','radius','glow'].forEach((k,i)=>root.style.setProperty('--'+k,t[i]));
}
const UNIT={cpu_uso:'%',gpu_uso:'%',ram:'%',disco:'%',cpu_temp:'°C',gpu_temp:'°C',rede_down:'MB/s',rede_up:'MB/s',fps:''};
function layout(grid,pg){
  const cols=pg.cols||3,rows=pg.rows||3;
  grid.style.gridTemplateColumns=`repeat(${cols},minmax(0,1fr))`;
  grid.style.gridTemplateRows=`repeat(${rows},minmax(0,1fr))`;
  grid.style.gridAutoRows='minmax(0,1fr)';
}
function tile(it,pg){
  const metric=it.type=='metric',discordCall=it.type=='discord_call',androidInfo=it.type=='android_info',info=it.metric=='clock'||it.metric=='weather',view=info?'info':it.view||'velocimetro';
  const e=document.createElement('div');e.className=metric?'t m '+view+(it.metric.startsWith('s:')?' s':''):discordCall?'t discord-call':androidInfo?'t android-info':'t';
  e.style.gridColumn='span '+Math.min(it.w||1,pg.cols||3);e.style.gridRow='span '+(it.h||1);
  if(it.color)e.style.setProperty('--c',it.color);
  if(androidInfo){
    e.appendChild(document.createElement('strong')).className='android-title';
    e.appendChild(document.createElement('div')).className='android-details';
  }
  if(discordCall){
    e.appendChild(document.createElement('b')).className='dc-status';
    e.appendChild(document.createElement('strong')).className='dc-channel';
    e.appendChild(document.createElement('small')).className='dc-guild';
    e.appendChild(document.createElement('div')).className='dc-people';
  }
  if(metric){
    const g=e.appendChild(document.createElement('div'));g.className='g';
    if(it.metric=='clock'){
      g.classList.add('clock-face');
      ['clock-hour','clock-minute','clock-second'].forEach(n=>{const hand=g.appendChild(document.createElement('i'));hand.className=n});
      g.appendChild(document.createElement('b')).className='clock-center';
    }else g.appendChild(document.createElement('b'));
    if(view=='barra')e.appendChild(document.createElement('i')).className='bar';
  }
  let pic=false;
  if(!metric&&!discordCall){
    const icon=it.img?'':iconOf(it);
    if(it.img){pic=true;const i=e.appendChild(new Image());i.src='/cover/'+it.img+location.search;i.draggable=false;i.onerror=()=>{i.remove();e.appendChild(document.createElement('span')).textContent=it.label}}
    else if(icon){pic=true;const i=e.appendChild(document.createElement('i'));i.className='ico';i.style.setProperty('--ico',`url(/icon/${icon}.svg)`);if(it.icolor)i.style.background=it.icolor}
  }
  e.title=it.label;
  if(!discordCall&&!androidInfo&&!(pic&&(NOTEXT||it.notext)))e.appendChild(document.createElement('span')).textContent=it.label;
  return e;
}
function value(e,it,m,w,discord){
  if(it.type=='discord_call'){
    const call=discord?.active_call,status=e.querySelector('.dc-status'),channel=e.querySelector('.dc-channel'),guild=e.querySelector('.dc-guild'),people=e.querySelector('.dc-people');
    if(!status)return;
    status.textContent=call?'● AO VIVO':discord?.connected?'● FORA DA CALL':'● DISCORD DESCONECTADO';
    channel.textContent=call?.channel||'Nenhuma call ativa';
    guild.textContent=call?call.guild:'Entre em uma call no Discord';
    people.innerHTML='';
    (call?.users||[]).slice(0,6).forEach(u=>{
      const p=document.createElement('div');p.className='dc-person';
      if(u.img){const img=new Image();img.src=u.img;img.alt='';p.appendChild(img)}
      else{const initial=document.createElement('i');initial.textContent=(u.name||'?').slice(0,1).toUpperCase();p.appendChild(initial)}
      const name=document.createElement('span');name.textContent=u.name+(u.self?' (você)':'');p.appendChild(name);people.appendChild(p);
    });
    if(call?.count>6){const more=document.createElement('small');more.textContent='+'+(call.count-6)+' participantes';people.appendChild(more)}
    return;
  }
  if(it.type=='android_info'){
    const title=e.querySelector('.android-title'),details=e.querySelector('.android-details');
    if(!title||!details)return;
    let d={};try{if(window.DeckAndroid?.getDeviceInfo)d=JSON.parse(window.DeckAndroid.getDeviceInfo()||'{}')}catch{}
    title.textContent=d.model?(d.manufacturer+' '+d.model).trim():'Informações do Android';
    details.innerHTML='';
    const rows=[['Bateria',d.batteryPct==null?'--':d.batteryPct+'%'+(d.charging?' · carregando':'')],['Android',d.androidVersion||'--'],['RAM livre',d.ramAvailableMb==null?'--':(d.ramAvailableMb/1024).toFixed(1)+' GB'],['Armazenamento livre',d.storageFreeGb==null?'--':d.storageFreeGb+' GB livres de '+d.storageTotalGb+' GB']];
    rows.forEach(([k,v])=>{const row=document.createElement('div');row.className='android-row';const a=document.createElement('span');a.textContent=k;const b=document.createElement('b');b.textContent=v;row.append(a,b);details.appendChild(row)});
    if(!d.model){const note=document.createElement('small');note.textContent='Abra este painel no aplicativo Android.';details.appendChild(note)}
    return;
  }
  if(it.type!='metric')return;
  if(it.metric=='clock'||it.metric=='weather'){
    const b=e.querySelector('b'),label=e.querySelector(':scope>span'),now=new Date();
    if(it.metric=='clock'){
      const style=it.clockStyle||'digital',face=e.querySelector('.clock-face');
      if(face){face.className='g clock-face clock-'+style+' markers-'+(it.clockMarkers||'numbers')+' hands-'+(it.clockHands||'classic');
        const h=now.getHours()%12+now.getMinutes()/60,mi=now.getMinutes()+now.getSeconds()/60,se=now.getSeconds();
        face.style.setProperty('--hour-angle',(h*30)+'deg');face.style.setProperty('--minute-angle',(mi*6)+'deg');face.style.setProperty('--second-angle',(se*6)+'deg');
        face.querySelector('.clock-second').style.display=it.showSeconds===false?'none':'';
      }
      b.textContent=now.toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit'});
      if(label)label.textContent=now.toLocaleDateString('pt-BR',{weekday:'long',day:'2-digit',month:'long'});
    }
    else{b.textContent=w?.city?w.icon+' '+w.temp+'°C':'--';if(label)label.textContent=w?.city?`${w.city}: ${w.text}. Sensação ${w.feels}°, mín. ${w.min}°, máx. ${w.max}°, chuva ${w.rain}%, umidade ${w.humidity}%`:'Escolha a cidade na tela do PC'}
    return;
  }
  const v=m[it.metric],b=e.querySelector('b'),text=String(v??''),num=parseFloat(text.replace(',','.'));
  b.textContent=v??'--';
  if(v!=null&&UNIT[it.metric])b.appendChild(document.createElement('small')).textContent=UNIT[it.metric];
  const temp=it.metric.endsWith('temp')||text.includes('°C');
  const max=it.max||(temp?90:it.metric=='fps'?144:text.includes('RPM')?3000:text.includes('MHz')?6000:100),min=temp?30:0;
  const f=isNaN(num)?0:Math.min(1,Math.max(0,(num-min)/(max-min)));
  e.style.setProperty('--f',f*100+'%');e.style.setProperty('--n',f);
  if(it.auto??((it.view||'velocimetro')!='numero'&&it.metric!='fps'))e.style.setProperty('--c',`hsl(${Math.round(220*(1-f))} 90% 55%)`);
  else if(it.color)e.style.setProperty('--c',it.color);
  else e.style.removeProperty('--c');
}
