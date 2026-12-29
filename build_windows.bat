@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo ==============================================
echo       DECK PC v21.4 - ELECTRON + REACT
echo ==============================================
where py >nul 2>nul || (echo ERRO: instale Python 3.11 x64.& exit /b 1)
where node >nul 2>nul || (echo ERRO: instale Node.js 22 LTS x64.& exit /b 1)
py -3.11-64 -c "import struct,sys; print('Python',sys.version); assert struct.calcsize('P') == 8, 'Python precisa ser 64 bits'"
if errorlevel 1 (echo ERRO: Python 3.11 x64 nao encontrado.& exit /b 1)
py -3.11-64 --version
if errorlevel 1 (echo ERRO: Python 3.11 x64 nao encontrado.& exit /b 1)
node --version
if errorlevel 1 goto erro
node -e "const v=process.versions.node.split('.').map(Number); if (!((v[0]===22 && v[1]>=12) || v[0]>=24) || process.arch!=='x64') process.exit(1)"
if errorlevel 1 (echo ERRO: use Node.js 22.12+ ou 24.x de 64 bits.& goto erro)
py -3.11-64 -m pip install --upgrade pip
if errorlevel 1 goto erro
py -3.11-64 -m pip install -r pc\requirements.txt pyinstaller
if errorlevel 1 goto erro
py -3.11-64 pc\preparar_icone.py
if errorlevel 1 goto erro
py -3.11-64 -m unittest discover -s tests -v
if errorlevel 1 goto erro
py -3.11-64 pc\baixar.py
if not exist pc\PresentMon.exe echo AVISO: PresentMon ausente; medicao de FPS podera ficar indisponivel.
if not exist pc\lhm\LibreHardwareMonitor.exe echo AVISO: LibreHardwareMonitor ausente; sensores de temperatura poderao ficar indisponiveis.
if not exist pc\platform-tools\adb.exe (echo ERRO: ADB nao foi baixado; conexao USB nao pode ser empacotada.& goto erro)
if exist build rmdir /s /q build
if exist dist\DeckBackend rmdir /s /q dist\DeckBackend
if exist Output rmdir /s /q Output
py -3.11-64 -m PyInstaller --noconfirm --clean --onedir --name DeckBackend --console --paths pc --collect-all pystray --collect-all PIL --collect-all obsws_python --collect-all win32com --hidden-import pythoncom --hidden-import pywintypes --hidden-import win32com.client --hidden-import win32gui --hidden-import win32gui_struct --hidden-import win32con --hidden-import win32api --hidden-import win32event --hidden-import win32timezone --hidden-import win32clipboard --add-data "pc\web;web" --add-data "pc\icons;icons" --add-data "pc\deck.ico;." pc\server.py
if errorlevel 1 goto erro
if not exist dist\DeckBackend\DeckBackend.exe (echo ERRO: backend nao foi compilado.& goto erro)
if exist backend-dist rmdir /s /q backend-dist
mkdir backend-dist
xcopy /e /i /y dist\DeckBackend backend-dist\DeckBackend >nul
if exist pc\PresentMon.exe copy /y pc\PresentMon.exe backend-dist\DeckBackend\_internal\ >nul
if exist pc\lhm xcopy /e /i /y pc\lhm backend-dist\DeckBackend\_internal\lhm >nul
if exist pc\platform-tools xcopy /e /i /y pc\platform-tools backend-dist\DeckBackend\_internal\platform-tools >nul
if not exist backend-dist\DeckBackend\_internal\icons\mdi.json (echo ERRO: MDI icons ausentes.& goto erro)
if not exist backend-dist\DeckBackend\_internal\icons\game-icons.json (echo ERRO: Game Icons ausentes.& goto erro)
call npm.cmd ci
if errorlevel 1 goto erro
call npm.cmd run dist:electron
if errorlevel 1 goto erro
if not exist Output\DeckPC-Setup-v21.4.0.exe (echo ERRO: o NSIS nao gerou o instalador esperado.& goto erro)
echo.
echo SUCESSO: Output\DeckPC-Setup-v21.3.1.exe
exit /b 0
:erro
echo.
echo FALHA. Consulte %%APPDATA%%\DeckPC\deck.log e o erro exibido acima.
exit /b 1
