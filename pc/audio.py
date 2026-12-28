"""Estado do mixer de áudio.

O mixer baseado em pycaw/comtypes foi desativado temporariamente nesta versão.
Em algumas instalações do Windows, a liberação de interfaces COM causava
ACCESS_VIOLATION (0xC0000005) e derrubava todo o backend. O serviço principal
não deve depender de um componente nativo instável.
"""
import queue
import time

state = {
    "items": [],
    "error": "Mixer de áudio temporariamente indisponível para proteger a estabilidade do Deck PC.",
    "available": False,
}
commands = queue.Queue()

def run():
    # Mantém a interface de estado e a fila compatíveis com o restante do app,
    # sem carregar bibliotecas COM no processo principal.
    while True:
        try:
            commands.get(timeout=30)
        except queue.Empty:
            pass
