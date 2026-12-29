# Deck PC v21.4.0 - Electron + React + Python

## Identidade visual 21.4.0
- Nova coleção de temas Graphite, Obsidian, Violet, Forest, Titanium e Porcelain.
- Interface de configuração renovada, com superfícies mais discretas, hierarquia tipográfica e estados de foco acessíveis.
- Atualização do aplicativo desktop consultando as versões publicadas no GitHub, com confirmação antes de executar o instalador.


O aplicativo desktop é Electron com renderer React. Para preservar a interface e os recursos existentes, o painel de configuração original é exibido dentro do shell React. O backend Python continua responsável por sensores, OBS, Discord, comandos, USB e API de rede. O mixer de áudio do Windows está temporariamente desativado nesta versão para impedir a falha nativa identificada no componente COM.

## Gerar o instalador Windows

Requisitos: Windows 10/11 x64, Python 3.11 x64, Node.js 22.12+ x64 ou 24.x x64 e internet durante a primeira compilação.

1. Extraia o projeto.
2. Abra a pasta `deck-pc-v21-electron-src` no VS Code.
3. No terminal integrado, execute `npm.cmd run dist`.
4. Aguarde a conclusão. O instalador será criado em `Output\DeckPC-Setup-v21.4.0.exe`.

O comando executa a preparação do backend Python, regenera o ícone Windows em múltiplas resoluções (incluindo 256x256), instala dependências Node de forma reproduzível, compila React e gera o instalador NSIS.

## Discord OAuth2 RPC

O comando RPC `AUTHORIZE` recebe `client_id`, `response_type: code` e `scopes`; não recebe `redirect_uri`. O endereço `http://127.0.0.1` é enviado somente na troca do código pelo token. Cadastre esse redirect URI no Developer Portal. Os escopos `rpc`, `rpc.voice.read` e `rpc.voice.write` são restritos: a aplicação precisa estar aprovada pelo Discord ou a conta utilizada precisa estar na lista de testadores autorizados. O código não consegue contornar essa exigência da plataforma.

O convite do bot fica disponível assim que o Client ID válido é salvo. O token é validado contra `/users/@me` antes de ser gravado. O bot precisa das permissões solicitadas e de um cargo acima dos membros que irá moderar.

## Funcionamento e dados

- Electron inicia e supervisiona o backend Python, mantém a bandeja e encerra a árvore de processos ao sair.
- Fechar a janela oculta o aplicativo na bandeja.
- A inicialização automática do desktop é controlada pelo Electron; a tarefa agendada da versão antiga é removida para evitar dois backends.
- O backend atende à rede local na porta TCP 8765; celular/tablet e PC devem estar na mesma rede.
- A conexão por cabo usa Android Platform Tools (ADB), baixado durante a compilação e incluído no backend.
- O LibreHardwareMonitor é configurado para iniciar seu endpoint de sensores somente em `127.0.0.1:8085`; alguns sensores de hardware exigem executar o Deck PC com privilégios de administrador. A captura de FPS pelo PresentMon também requer privilégios elevados; com o RTSS aberto, o Deck pode ler os FPS por ele.
- Não exponha a porta do Deck diretamente à internet nem faça encaminhamento dela no roteador.
- Configurações e logs ficam em `%APPDATA%\DeckPC`; os principais logs são `deck.log` e `electron.log`.
- A tela original é mantida no iframe local para preservar o design e os recursos, com correções na persistência e atualização dos painéis.


### Estabilidade 21.2

O mixer COM baseado em pycaw/comtypes foi temporariamente desativado porque podia provocar uma falha nativa do Windows (0xC0000005) e encerrar o backend inteiro. A busca de cidades agora valida entradas, possui timeout e mensagens de erro próprias. O Electron aplica espera progressiva entre reinicializações do backend.


### Novidades 21.4.0
- Menos lag nos jogos: o deck roda com prioridade abaixo do normal, a coleta de métricas ficou mais leve e o NVIDIA e o OBS são consultados com menos frequência.
- Otimização agora mostra um aviso no meio da tela que some sozinho.

### Novidades 21.3.0
- Widget independente de Call Discord para adicionar em qualquer tela; acompanha a chamada de voz ativa, canal, servidor e participantes.
- Botão de otimização do PC disponível como bloco adicionável no display remoto, além do atalho no topo.
- O bloco de otimização informa o andamento e o resultado diretamente na tela do celular/tablet.
