import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';

function App(){
  const [status,setStatus]=useState('Iniciando serviço local…');
  const [online,setOnline]=useState(false);
  const [url,setUrl]=useState('http://127.0.0.1:8765/config.html?electron=1');
  const [autostart,setAutostart]=useState(true);
  const [busy,setBusy]=useState(false);

  async function refresh(){
    try{
      const ok=await window.deck.checkBackend();
      if(!ok) throw new Error('backend offline');
      setOnline(true); setStatus('Servidor ativo • v21.2');
      setUrl('http://127.0.0.1:8765/config.html?electron=1');
    }catch(e){setOnline(false);setStatus('Aguardando o serviço local…');}
  }
  useEffect(()=>{refresh(); const t=setInterval(refresh,1800); return ()=>clearInterval(t)},[]);
  useEffect(()=>{window.deck?.getAutostart?.().then(setAutostart).catch(()=>{})},[]);
  async function toggleAuto(v){setAutostart(v);try{const actual=await window.deck.setAutostart(v);setAutostart(!!actual)}catch(e){setAutostart(!v);setStatus('Não foi possível alterar a inicialização: '+e.message)}}
  async function openTray(){await window.deck?.showWindow?.()}
  async function minimize(){await window.deck?.minimize?.()}
  return <div className="app">
    <header className="topbar">
      <div className="brand"><img src="./deck.ico" /><div><b>DECK PC</b><small>PAINEL DE CONTROLE</small></div></div>
      <div className="connection"><i className={online?'on':'off'}></i><span>{status}</span></div>
      <div className="window-actions"><button title="Minimizar" onClick={minimize}>−</button><button title="Ocultar na bandeja" onClick={()=>window.deck.hideWindow()}>×</button></div>
    </header>
    <main>
      <section className="hero">
        <div><div className="eyebrow">AMBIENTE DESKTOP</div><h1>Seu Deck, sempre pronto.</h1><p>O serviço fica ativo em segundo plano. O celular e o tablet se conectam pela mesma rede local.</p></div>
        <div className="hero-actions"><button className="primary" onClick={()=>document.querySelector('#deck-frame')?.contentWindow?.location.reload()}>Atualizar painel</button><button onClick={()=>window.deck.openLocalPage()}>Abrir painel em janela</button></div>
      </section>
      <section className="settings">
        <div className="setting">
          <div><b>Iniciar com o Windows</b><p>O Deck será iniciado automaticamente ao entrar na sua conta.</p></div>
          <label className="switch"><input type="checkbox" checked={autostart} onChange={e=>toggleAuto(e.target.checked)}/><span></span></label>
        </div>
        <div className="setting">
          <div><b>Executar em segundo plano</b><p>Fechar esta janela apenas oculta o Deck na bandeja do sistema.</p></div>
          <span className="pill">ATIVO</span>
        </div>
      </section>
      <section className="deck-area">
        <div className="section-title"><div><span className="eyebrow">CONFIGURAÇÃO</span><h2>Painel do Deck</h2></div><span className="local">● SERVIÇO LOCAL</span></div>
        {online ? <iframe id="deck-frame" title="Configuração Deck PC" src={url} /> :
          <div className="offline"><div className="spinner"></div><b>Conectando ao serviço do Deck…</b><p>Se isso demorar, verifique o registro em %APPDATA%\DeckPC\deck.log.</p><button onClick={refresh}>Tentar novamente</button></div>}
      </section>
    </main>
    <footer>Deck PC v21.2 • Electron + React • Backend Python local</footer>
  </div>
}
createRoot(document.getElementById('root')).render(<App/>);
