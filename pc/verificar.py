# Libera o firewall, inicia o programa e diz se ele respondeu.
import os, sys, time, socket, ctypes, subprocess
base = os.path.dirname(os.path.abspath(__file__))
exe = sys.executable.replace("python.exe", "pythonw.exe")

def running():
    try: socket.create_connection(("127.0.0.1", 8765), 0.5).close(); return True
    except OSError: return False

import extras
extras.stop_old()
if not ctypes.windll.shell32.IsUserAnAdmin():
    print("ATENÇÃO: feche e execute iniciar.bat como administrador (firewall, FPS e temperaturas).")
else:
    print("Firewall liberado para a rede local." if extras.firewall() else "Não consegui configurar o firewall.")
    if extras.autostart(): extras.autostart(True); print("Início com o Windows atualizado para esta versão.")
for ip, name in extras.addresses(): print("Endereço deste PC:", ip, "-", name)

if running():
    print("Já existe um Deck PC aberto (talvez uma versão antiga). Encerre-o e execute de novo.")
else:
    subprocess.Popen([exe, os.path.join(base, "server.py")], cwd=base)
    for _ in range(30):
        if running(): print("Programa iniciado. Use o QR code da tela de configuração."); break
        time.sleep(0.5)
    else:
        log = os.path.join(base, "deck.log")
        print("O programa NÃO iniciou. Erro:")
        subprocess.run([sys.executable.replace("pythonw.exe", "python.exe"), "-c", "import server"], cwd=base)
        if os.path.exists(log): print(open(log, encoding="utf-8").read()[-1500:])
