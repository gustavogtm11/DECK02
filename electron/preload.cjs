const {contextBridge,ipcRenderer}=require('electron');
contextBridge.exposeInMainWorld('deck',{
  hideWindow:()=>ipcRenderer.invoke('window:hide'),
  minimize:()=>ipcRenderer.invoke('window:minimize'),
  showWindow:()=>ipcRenderer.invoke('window:show'),
  openLocalPage:()=>ipcRenderer.invoke('window:open-local'),
  checkBackend:()=>ipcRenderer.invoke('backend:status'),
  getAutostart:()=>ipcRenderer.invoke('autostart:get'),
  setAutostart:(enabled)=>ipcRenderer.invoke('autostart:set',enabled)
});
