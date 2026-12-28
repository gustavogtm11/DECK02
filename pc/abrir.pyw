# Compatibilidade com atalhos antigos: abre a janela nativa do Deck PC.
import os, sys, subprocess
base = os.path.dirname(os.path.abspath(__file__))
subprocess.Popen([sys.executable, os.path.join(base, "desktop.py")])
