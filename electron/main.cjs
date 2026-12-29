const {app,BrowserWindow,Tray,Menu,nativeImage,ipcMain,shell,dialog}=require('electron');
const path=require('path'),fs=require('fs'),http=require('http'),https=require('https');
const {spawn,spawnSync}=require('child_process');
const PORT=8765, BUILD='deck-pc-21.4.0-electron';
const dataDir=path.join(app.getPath('appData'),'DeckPC');
try{fs.mkdirSync(dataDir,{recursive:true});app.setPath('userData',dataDir)}catch{}
const isDev=!app.isPackaged;
const LOCAL_CONFIG_URL='http://127.0.0.1:'+PORT+'/config.html?electron=1';
let win=null,tray=null,backend=null,backendPid=null,quitting=false,restartTimer=null,quitWatcher=null,quitPoll=null,healthTimer=null,restartAttempts=0,starting=false;
const autoStartFile=()=>path.join(dataDir,'autostart.json');
function log(s){try{fs.mkdirSync(dataDir,{recursive:true});fs.appendFileSync(path.join(dataDir,'electron.log'),new Date().toISOString()+' '+s+'\n')}catch{}}
function request(route,method='GET',body=null){return new Promise(resolve=>{
 const data=body===null?null:Buffer.from(JSON.stringify(body));
 const req=http.request({hostname:'127.0.0.1',port:PORT,path:route,method,timeout:1200,headers:data?{'Content-Type':'application/json','Content-Length':data.length,'X-Deck':'1'}:{}},res=>{
  let raw='';res.setEncoding('utf8');res.on('data',x=>raw+=x);res.on('end',()=>{let parsed={};try{parsed=JSON.parse(raw)}catch{}resolve({ok:res.statusCode>=200&&res.statusCode<300,status:res.statusCode,data:parsed})});
 });
 req.on('timeout',()=>{req.destroy();resolve({ok:false,status:0,data:{}})});
 req.on('error',()=>resolve({ok:false,status:0,data:{}}));
 if(data)req.write(data);req.end();
});}
async function alive(){const r=await request('/health');return r.ok&&r.data?.app==='DeckPC'}
const loginArgs=()=>isDev?[path.join(__dirname,'..'),'--background']:['--background'];
function setAutoStart(enabled){const value=!!enabled;app.setLoginItemSettings({openAtLogin:value,args:loginArgs()});try{fs.mkdirSync(dataDir,{recursive:true});const tmp=autoStartFile()+'.tmp';fs.writeFileSync(tmp,JSON.stringify({enabled:value}),'utf8');fs.renameSync(tmp,autoStartFile())}catch(e){log('Autostart preference save error: '+e.message)}return value}
function getAutoStart(){try{return !!JSON.parse(fs.readFileSync(autoStartFile(),'utf8')).enabled}catch{return app.getLoginItemSettings().openAtLogin}}
function removeLegacyAutostart(){
 if(process.platform!=='win32')return;
 try{spawnSync('schtasks',['/Delete','/TN','DeckPC','/F'],{windowsHide:true,stdio:'ignore',timeout:10000})}catch(e){log('Legacy scheduled task cleanup: '+e.message)}
}
const iconPath=()=>app.isPackaged?path.join(process.resourcesPath,'deck.ico'):path.join(__dirname,'..','pc','deck.ico');
function killPidTree(pid){
 if(!pid)return;
 if(process.platform==='win32')spawnSync('taskkill',['/PID',String(pid),'/T','/F'],{windowsHide:true,stdio:'ignore',timeout:10000});
 else {try{process.kill(pid,'SIGTERM')}catch{}}
}
async function stopStaleBackend(){
 const health=await request('/health');
 if(health.ok&&health.data?.app==='DeckPC'&&health.data?.pid){
  log('Encontrado backend Deck PC remanescente; encerrando a árvore antiga antes de iniciar uma sessão supervisionada.');
  try{killPidTree(health.data.pid)}catch(e){log('Falha ao encerrar backend remanescente: '+e.message)}
  for(let i=0;i<40;i++){if(!(await request('/info')).ok)return false;await new Promise(r=>setTimeout(r,250))}
  throw new Error('O backend anterior continua ocupando a porta 8765. Feche os processos antigos do Deck PC e tente novamente.');
 }
 const oldInfo=await request('/info');
 if(oldInfo.ok&&oldInfo.data?.version){
  log('Encontrado backend antigo; solicitando encerramento controlado.');
  await request('/quit','POST',{});
  for(let i=0;i<40;i++){if(!(await request('/info')).ok)return false;await new Promise(r=>setTimeout(r,250))}
  throw new Error('A versão antiga do backend continua ocupando a porta 8765. Feche os processos antigos do Deck PC e tente novamente.');
 }
 if(health.status!==0)throw new Error('A porta 8765 está ocupada por outro programa. Feche-o antes de iniciar o Deck PC.');
 return false;
}
function watchBackendRequests(){
 try{
  const marker=path.join(dataDir,'quit.request');
  try{if(fs.existsSync(marker))fs.unlinkSync(marker)}catch{}
  const autoMarker=path.join(dataDir,'autostart.request');
  const consumeQuit=()=>{
   if(!fs.existsSync(marker))return;
   try{fs.unlinkSync(marker)}catch{}
   log('Solicitação de encerramento recebida pelo painel.');
   app.quit();
  };
  const consumeAuto=()=>{
   if(!fs.existsSync(autoMarker))return;
   try{
    const request=JSON.parse(fs.readFileSync(autoMarker,'utf8'));
    fs.unlinkSync(autoMarker);
    setAutoStart(!!request.on);
    log('Inicialização automática alterada pelo painel: '+!!request.on);
   }catch(e){log('Falha ao aplicar autostart solicitado pelo painel: '+e.message);try{fs.unlinkSync(autoMarker)}catch{}}
  };
  const consume=()=>{consumeQuit();consumeAuto()};
  quitPoll=setInterval(consume,500);
  quitWatcher=fs.watch(dataDir,(_,filename)=>{if(['quit.request','autostart.request'].includes(String(filename)))consume()});
 }catch(e){log('Não foi possível monitorar encerramento: '+e.message)}
}
function scheduleBackendRestart(reason){
 if(quitting||restartTimer||starting)return;
 restartAttempts=Math.min(restartAttempts+1,8);
 const delay=Math.min(30000,1500*Math.pow(2,restartAttempts-1));
 log('Reinicialização agendada ('+reason+') em '+delay+'ms; tentativa '+restartAttempts+'.');
 restartTimer=setTimeout(async()=>{
  restartTimer=null;
  try{if(backend)stopBackendTree();await startBackend();}
  catch(e){log('Backend restart failed: '+(e.stack||e));scheduleBackendRestart('falha ao iniciar');}
 },delay);
}
function startHealthWatch(){
 if(healthTimer)clearInterval(healthTimer);
 healthTimer=setInterval(async()=>{
  if(quitting||starting||!backend)return;
  if(!(await alive())){
   log('Health check falhou; reiniciando backend supervisionado.');
   stopBackendTree();scheduleBackendRestart('health check sem resposta');
  }
 },8000);
}
async function startBackend(){
 starting=true;
 try {
 await stopStaleBackend();
 const exe=isDev?path.join(__dirname,'..','pc','server.py'):path.join(process.resourcesPath,'backend','DeckBackend.exe');
 if(!isDev&&!fs.existsSync(exe))throw new Error('Backend não encontrado: '+exe);
 const args=isDev?['-3.11-64',exe]:[],cmd=isDev?'py':exe;
 fs.mkdirSync(dataDir,{recursive:true});
 log('Iniciando backend: '+cmd+' '+args.join(' '));
 const child=spawn(cmd,args,{windowsHide:true,stdio:'ignore',cwd:path.dirname(exe),env:{...process.env,DECK_ELECTRON:'1',DECK_DATA_DIR:dataDir,DECK_APP_EXE:process.execPath,DECK_APP_ARGS:isDev?'"'+path.join(__dirname,'..')+'"':'',DECK_APP_DIR:isDev?path.join(__dirname,'..'):path.dirname(process.execPath),DECK_APP_ICON:iconPath()}});
 backend=child;backendPid=child.pid;
 child.on('error',e=>log('Backend start error: '+e.stack));
 child.on('exit',(code,signal)=>{
  log('Backend exit: '+code+' signal='+signal);
  // Ignora a saída de processos encerrados intencionalmente ou substituídos.
  if(backend===child){backend=null;backendPid=null;scheduleBackendRestart('processo backend encerrou');}
 });
 for(let i=0;i<100;i++){
  if(await alive()){restartAttempts=0;log('Backend pronto na porta '+PORT);starting=false;startHealthWatch();return}
  if(!backend||backend.exitCode!==null)break;
  await new Promise(r=>setTimeout(r,250));
 }
 throw new Error('Backend não iniciou na porta '+PORT+'. Consulte '+path.join(dataDir,'deck.log'));
 } catch(e) { starting=false; throw e; }
}

function compareVersions(a,b){
 const x=String(a||'0').replace(/^v/,'').split('.').map(Number),y=String(b||'0').replace(/^v/,'').split('.').map(Number);
 for(let i=0;i<3;i++){const d=(x[i]||0)-(y[i]||0);if(d)return d}return 0;
}
function githubJson(url){
 return new Promise((resolve,reject)=>{
  const req=https.get(url,{headers:{'User-Agent':'DeckPC-Updater','Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'},timeout:12000},res=>{
   let body='';res.setEncoding('utf8');res.on('data',v=>body+=v);res.on('end',()=>{if(res.statusCode!==200)return reject(new Error('GitHub respondeu '+res.statusCode));try{resolve(JSON.parse(body))}catch(e){reject(e)}});
  });req.on('timeout',()=>req.destroy(new Error('Tempo esgotado ao consultar atualizações.')));req.on('error',reject);
 });
}
function downloadInstaller(url,destination){
 return new Promise((resolve,reject)=>{
  const file=fs.createWriteStream(destination);let settled=false;file.on('error',e=>fail(e));
  const fail=e=>{if(settled)return;settled=true;try{file.close();fs.unlinkSync(destination)}catch{}reject(e)};
  const get=(address,redirects=0)=>https.get(address,{headers:{'User-Agent':'DeckPC-Updater'},timeout:30000},res=>{
   if([301,302,303,307,308].includes(res.statusCode)&&res.headers.location&&redirects<5){res.resume();get(new URL(res.headers.location,address).toString(),redirects+1);return}
   if(res.statusCode!==200){res.resume();fail(new Error('Download respondeu '+res.statusCode));return}
   res.pipe(file);file.on('finish',()=>file.close(()=>{if(settled)return;settled=true;resolve(destination)}));
  }).on('timeout',function(){this.destroy(new Error('Tempo esgotado no download.'))}).on('error',fail);
  get(url);
 });
}
async function checkForDesktopUpdate(){
 if(!app.isPackaged||quitting)return;
 try{
  const release=await githubJson('https://api.github.com/repos/gustavogtm11/DECK02/releases/latest');
  const latest=String(release.tag_name||'').replace(/^v/,'');
  if(!latest||compareVersions(latest,app.getVersion())<=0)return;
  const asset=(release.assets||[]).find(x=>/^DeckPC-Setup-v.*\.exe$/i.test(x.name));
  if(!asset)return;
  const choice=await dialog.showMessageBox(win||undefined,{type:'info',title:'Atualização do Deck PC disponível',message:'Uma nova versão está pronta.',detail:'Versão instalada: '+app.getVersion()+'\nNova versão: '+latest+'\n\nO instalador será baixado e aberto para atualizar o programa. Suas configurações ficam preservadas.',buttons:['Atualizar agora','Depois'],defaultId:0,cancelId:1,noLink:true});
  if(choice.response!==0)return;
  const destination=path.join(dataDir,asset.name);
  try{fs.mkdirSync(dataDir,{recursive:true});await downloadInstaller(asset.browser_download_url,destination)}
  catch(e){log('Update download failed: '+e.message);await dialog.showMessageBox(win||undefined,{type:'error',title:'Falha ao baixar atualização',message:e.message});return}
  const openError=await shell.openPath(destination);
  if(openError){await dialog.showMessageBox(win||undefined,{type:'error',title:'Não foi possível abrir o instalador',message:openError});return}
  quitting=true;app.quit();
 }catch(e){log('Update check skipped: '+(e.stack||e))}
}

function createWindow(){
 if(win&&!win.isDestroyed()){win.show();win.focus();return}
 win=new BrowserWindow({width:1420,height:960,minWidth:980,minHeight:700,show:!process.argv.includes('--background'),backgroundColor:'#10130f',title:'Deck PC',icon:iconPath(),autoHideMenuBar:true,webPreferences:{preload:path.join(__dirname,'preload.cjs'),contextIsolation:true,nodeIntegration:false,sandbox:true}});
 win.webContents.setWindowOpenHandler(({url})=>{
  try{const u=new URL(url);if(u.protocol==='https:'&&u.hostname==='discord.com'&&u.pathname==='/oauth2/authorize')shell.openExternal(url)}catch{}
  return {action:'deny'};
 });
 if(isDev)win.loadURL('http://127.0.0.1:5173');else win.loadFile(path.join(__dirname,'..','dist','index.html'));
 win.webContents.on('did-fail-load',(_,code,desc,url)=>log(`Renderer load failed ${code}: ${desc} (${url})`));
 win.webContents.on('render-process-gone',(_,details)=>log('Renderer process gone: '+JSON.stringify(details)));
 win.on('close',e=>{if(!quitting){e.preventDefault();win.hide()}});win.on('closed',()=>win=null);
}
function createTray(){try{let img=nativeImage.createFromPath(iconPath());if(img.isEmpty())img=nativeImage.createEmpty();tray=new Tray(img);tray.setToolTip('Deck PC');tray.setContextMenu(Menu.buildFromTemplate([{label:'Abrir Deck PC',click:()=>createWindow()},{type:'separator'},{label:'Encerrar Deck PC',click:()=>{quitting=true;app.quit()}}]));tray.on('double-click',()=>createWindow())}catch(e){log('Tray error '+e.stack)}}
function stopBackendTree(){
 const pid=backendPid||backend?.pid;
 if(pid){try{killPidTree(pid)}catch(e){log('Falha ao encerrar backend: '+e.message)}}
 backend=null;backendPid=null;
}
const hasSingleInstanceLock=app.requestSingleInstanceLock();
if(!hasSingleInstanceLock)app.quit();
app.on('second-instance',()=>createWindow());
app.whenReady().then(async()=>{
 try{
  removeLegacyAutostart();
  watchBackendRequests();
  let started=false,lastError=null;
  for(let attempt=1;attempt<=4&&!started;attempt++){
   try{await startBackend();started=true}
   catch(e){lastError=e;log('Falha na inicialização '+attempt+'/4: '+(e.stack||e));if(backend)stopBackendTree();if(attempt<4)await new Promise(r=>setTimeout(r,1500*attempt));}
  }
  if(!started)throw lastError||new Error('Backend não iniciou após 4 tentativas.');
  try{const saved=JSON.parse(fs.readFileSync(autoStartFile(),'utf8'));app.setLoginItemSettings({openAtLogin:!!saved.enabled,args:loginArgs()})}catch{setAutoStart(true)}
  createTray();if(!process.argv.includes('--background'))createWindow();setTimeout(()=>checkForDesktopUpdate(),5000);
 }catch(e){log(e.stack||String(e));dialog.showErrorBox('Deck PC não iniciou',String(e)+'\n\nLogs: '+dataDir);app.quit()}
});
app.on('activate',()=>createWindow());
app.on('before-quit',()=>{quitting=true;if(restartTimer)clearTimeout(restartTimer);if(healthTimer)clearInterval(healthTimer);if(quitWatcher){try{quitWatcher.close()}catch{};quitWatcher=null}if(quitPoll){clearInterval(quitPoll);quitPoll=null}stopBackendTree()});
ipcMain.handle('window:hide',()=>win?.hide());
ipcMain.handle('window:minimize',()=>win?.minimize());
ipcMain.handle('window:show',()=>createWindow());
ipcMain.handle('window:open-local',()=>shell.openExternal(LOCAL_CONFIG_URL));
ipcMain.handle('backend:status',()=>alive());
ipcMain.handle('autostart:get',()=>getAutoStart());
ipcMain.handle('autostart:set',(_,enabled)=>setAutoStart(enabled));
