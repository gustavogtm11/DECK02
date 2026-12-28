"""Compatibilidade com instalações antigas. A interface principal agora é Electron/React."""
import os, sys, subprocess
if getattr(sys, "frozen", False):
    exe = os.path.join(os.path.dirname(sys.executable), "..", "DeckPC.exe")
    if os.path.exists(exe): subprocess.Popen([exe])
else:
    print("Execute o aplicativo Electron pela pasta electron.")
