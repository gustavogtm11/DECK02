import re, sys, json, os, csv, time, secrets, socket, threading, subprocess, webbrowser, collections, ctypes, urllib.request, traceback, faulthandler
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import psutil, keyboard, segno, extras, audio, discordrpc, weather

BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
extras.migrate()
CFG = os.path.join(extras.DATA, "config.json")
PORT = 8765
VERSION = "21.4.0"
BUILD_ID = "deck-pc-21.4.0-electron"
seen = {}

class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # no Windows, evita duas versões na mesma porta
USB_PORT = 8766  # só o cabo usa: nunca libera a configuração
metrics = {}
usb_status = {"available": False, "message": "Preparando ADB..."}
optimization = {"running": False, "done": False, "result": None, "message": "Pronto"}
optimization_lock = threading.Lock()

def log_error(label):
    try:
        with open(os.path.join(extras.DATA, "deck.log"), "a", encoding="utf-8") as log:
            log.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] {label}\n")
            traceback.print_exc(file=log)
    except Exception:
        pass

def resilient(target, name):
    """Mantém serviços auxiliares vivos e registra falhas em vez de perdê-los silenciosamente."""
    while True:
        try:
            target()
            if name in ("servidor HTTP", "servidor USB"):
                raise RuntimeError(f"{name} terminou inesperadamente")
            return
        except Exception:
            log_error(name)
            time.sleep(2)

def optimize_worker():
    global optimization
    try:
        # Prioridade baixa apenas nesta thread: não rebaixa o jogo nem o processo inteiro.
        try:
            ctypes.windll.kernel32.SetThreadPriority(ctypes.windll.kernel32.GetCurrentThread(), -2)
        except Exception:
            pass
        result = extras.optimize_temp()
        optimization.update(running=False, done=True, result=result,
            message=f"Concluído: {result['files']} arquivos temporários removidos.")
    except Exception as e:
        optimization.update(running=False, done=True, result=None, message=f"Não foi possível concluir: {e}")
        log_error("otimização")


def save(c):
    os.makedirs(extras.DATA, exist_ok=True)
    temp = CFG + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=2)
        f.flush(); os.fsync(f.fileno())
    os.replace(temp, CFG)

def load():
    if os.path.exists(CFG):
        with open(CFG, encoding="utf-8") as f: return json.load(f)
    m = lambda k, l: {"type": "metric", "metric": k, "label": l}
    c = {"token": str(secrets.randbelow(900000) + 100000), "theme": "Graphite", "pages": [
        {"name": "Monitor", "cols": 3, "items": [m("fps","FPS"), m("cpu_temp","Temp. CPU"), m("gpu_temp","Temp. GPU"),
            m("cpu_uso","CPU"), m("gpu_uso","GPU"), m("ram","RAM")]}]}
    save(c); return c

config = load()
if not config.get("panels2"):
    for name, kind in (("Mixer", "mixer"), ("Call do Discord", "discord")):
        if not any(p.get("type") == kind for p in config["pages"]): config["pages"].append({"name": name, "type": kind, "items": []})
    config["panels"] = config["panels2"] = True; save(config)
if not config.get("v16"):
    mon = next((p for p in config["pages"] if p["name"] == "Monitor"), None)
    if mon:
        mon["cols"], mon["rows"] = max(4, mon.get("cols", 3)), max(3, mon.get("rows", 3))
        have = {i.get("metric") for i in mon["items"]}
        mon["items"][:0] = [{"type": "metric", "metric": m, "label": n, "w": 2} for m, n in (("clock", "Relógio"), ("weather", "Clima")) if m not in have]
    keys = (("Abrir NVIDIA", "alt+z"), ("Gravar tela", "alt+f9"), ("Salvar replay", "alt+f10"), ("Ligar replay", "alt+shift+f10"), ("Print", "alt+f1"),
            ("Modo foto", "alt+f2"), ("Filtros", "alt+f3"), ("Estatísticas", "alt+r"))
    config["pages"].append({"name": "NVIDIA", "cols": 4, "rows": 2, "items": [{"type": "button", "label": n, "action": "tecla", "value": v} for n, v in keys]})
    config["v16"] = True; save(config)

sensors = {}
gpu_cache = {"at": 0.0, "value": {}}
auto_cache = {"at": 0.0, "value": None}

def cached_autostart():
    # o Windows só é consultado a cada 30 s, em vez de a cada atualização da tela de configuração
    if time.time() - auto_cache["at"] > 30:
        auto_cache.update(at=time.time(), value=extras.autostart())
    return auto_cache["value"]

def lhm():
    """Temperaturas: LibreHardwareMonitor (porta 8085) e, em placas NVIDIA, nvidia-smi."""
    cpu, fallback, found = [], [], {}
    def walk(n, hw="", cat="", path=()):
        name = str(n.get("Text") or "")
        value = str(n.get("Value") or "")
        children = n.get("Children") or []
        path = (*path, name)
        if not children and any(c.isdigit() for c in value):
            key = "s:" + str(n.get("SensorId") or "/".join(path))
            found[key], sensors[key] = value, " / ".join(path[-3:])
        img = str(n.get("ImageURL") or "").lower()
        if "cpu" in img: hw = "cpu"
        elif any(x in img for x in ("nvidia", "ati.png", "amd", "intel.")): hw = "gpu"
        if name in ("Temperatures", "Load"): cat = name
        try: val = round(float(value.split()[0].replace(",", ".")))
        except (ValueError, IndexError): val = None
        if val is not None and hw == "cpu" and cat == "Temperatures" and "Distance" not in name:
            (cpu if any(x in name for x in ("Package", "Tctl", "Average")) else fallback).append(val)
        if val is not None and hw == "gpu" and name == "GPU Core":
            key = {"Temperatures": "gpu_temp", "Load": "gpu_uso"}.get(cat)
            if key: found[key] = max(val, found.get(key, 0))
        for child in children:
            if isinstance(child, dict): walk(child, hw, cat, path)
    try:
        with urllib.request.urlopen("http://127.0.0.1:8085/data.json", timeout=1) as r: walk(json.load(r))
    except Exception: pass
    temps = [v for v in (cpu or fallback) if v > 0]
    if temps: found["cpu_temp"] = max(temps)
    now = time.time()
    try:
        if now - gpu_cache["at"] < 4: raise StopIteration
        gpu_cache["at"] = now
        out = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=2, creationflags=extras.HIDE).stdout
        gpu_cache["value"] = dict(zip(("gpu_temp", "gpu_uso"), [int(x) for x in out.splitlines()[0].split(",")]))
    except StopIteration: pass
    except Exception: gpu_cache["value"] = {}
    found.update(gpu_cache["value"])
    return found

frames = collections.deque(maxlen=4000)

fps_status = "iniciando"

def presentmon():
    global fps_status
    exe = os.path.join(BASE, "PresentMon.exe")
    if not os.path.exists(exe): fps_status = "PresentMon.exe não está na pasta pc"; return
    if not ctypes.windll.shell32.IsUserAnAdmin(): fps_status = "abra o programa como administrador"; return
    p = subprocess.Popen([exe, "--output_stdout", "--stop_existing_session", "--v1_metrics"], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, errors="ignore", creationflags=extras.HIDE)
    cols, last = None, ""
    for row in csv.reader(p.stdout):
        if cols is None:
            low = [c.lower() for c in row]
            t = next((i for i, c in enumerate(low) if c in ("msbetweenpresents", "frametime")), None)
            if t is not None and "processid" in low:
                cols = (low.index("processid"), t, low.index("application")); fps_status = "lendo; abra um jogo"
            elif row: last = ",".join(row); fps_status = last
            continue
        try:
            frames.append((time.time(), int(row[cols[0]]), float(row[cols[1]]), row[cols[2]].lower()))
            fps_status = "lendo quadros"
        except (ValueError, IndexError): pass
    fps_status = "PresentMon encerrou: " + (last or f"código {p.wait()}")

def fps():
    """FPS da janela em primeiro plano; se ela não desenhar, o do programa com mais quadros."""
    pid = ctypes.c_ulong()
    u = ctypes.windll.user32
    u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
    shared = extras.rtss()
    if pid.value in shared: return shared[pid.value]
    by = collections.defaultdict(list)
    for t, p, ms, app in list(frames):
        if time.time() - t < 1.5 and app not in ("dwm.exe", "explorer.exe"): by[p].append(ms)
    ms = by.get(pid.value) or max(by.values(), key=len, default=[])
    return round(1000 * len(ms) / sum(ms)) if len(ms) > 10 and sum(ms) else None

def collect():
    last, t = psutil.net_io_counters(), time.time()
    while True:
        time.sleep(1.0)
        try:
            net, now = psutil.net_io_counters(), time.time()
            data = {"cpu_uso": round(psutil.cpu_percent()), "ram": round(psutil.virtual_memory().percent),
                    "disco": round(psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\").percent),
                    "rede_down": round((net.bytes_recv - last.bytes_recv) / (now - t) / 1e6, 1),
                    "rede_up": round((net.bytes_sent - last.bytes_sent) / (now - t) / 1e6, 1), "fps": fps(), **lhm()}
            last, t = net, now
            metrics.clear(); metrics.update(data)
        except Exception as e: print("Erro nas métricas:", e)

obs_muted = {}
DISCORD_KEYS = {"ctrl+alt+shift+1": "mute", "ctrl+alt+shift+2": "deaf"}

def watch_obs():
    """Lê do OBS o estado dos áudios que têm botão no deck."""
    while True:
        names = {i["value"].partition(":")[2] for p in config["pages"] for i in p["items"] if str(i.get("value", "")).startswith("ToggleInputMute:")}
        for name in names:
            try: obs_muted[name] = extras.obs("GetInputMute", {"inputName": name})["inputMuted"]
            except Exception: obs_muted.pop(name, None)
        time.sleep(5)

def muted(item):
    """True ou False para botões de mutar; None para os demais ou sem leitura."""
    a, v = item.get("action"), str(item.get("value", ""))
    if a == "mute" or v == "volume mute":
        key = "master" if v == "volume mute" else v
        return next((c["mute"] for c in audio.state["items"] if c["id"] == key), None)
    if a == "obs" and v.startswith("ToggleInputMute:"): return obs_muted.get(v.partition(":")[2])
    if a == "tecla" and v in DISCORD_KEYS: return (discordrpc.state.get("me") or {}).get(DISCORD_KEYS[v])

def states():
    all_items = ((f"{n}:{k}", muted(i)) for n, p in enumerate(config["pages"]) for k, i in enumerate(p["items"]) if i.get("type") == "button")
    return {key: value for key, value in all_items if value is not None}

def run(item):
    a, v = item.get("action"), item.get("value", "")
    if a == "mute":
        for c in audio.state["items"]:
            if c["id"] == v:
                c["mute"] = not c["mute"]; audio.commands.put({"id": v, "mute": c["mute"]})
        return
    me = discordrpc.state.get("me")
    if a == "tecla" and v in DISCORD_KEYS and me:  # Discord conectado: dispensa configurar atalho
        key = DISCORD_KEYS[v]; me[key] = not me[key]
        discordrpc.commands.put({"act": "me", key: me[key]})
    elif a == "tecla":
        keyboard.press(v)
        time.sleep(0.05)  # o Discord ignora toques instantâneos
        keyboard.release(v)
    elif a == "texto": keyboard.write(v)
    elif a == "abrir": os.startfile(v)
    elif a == "app": subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + v])
    elif a == "bloquear": ctypes.windll.user32.LockWorkStation()
    elif a == "obs":
        cmd, _, arg = v.partition(":")
        key = {"SetCurrentProgramScene": "sceneName", "ToggleInputMute": "inputName"}.get(cmd)
        extras.obs(cmd, {key: arg} if key else None)

def usb():
    """Cabo USB: o celular acessa 127.0.0.1:8765 e o ADB leva até o PC."""
    import shutil
    local_adb = os.path.join(BASE, "platform-tools", "adb.exe")
    adb = local_adb if os.path.exists(local_adb) else shutil.which("adb")
    if not adb:
        usb_status.update(available=False, message="ADB não encontrado; use Wi-Fi ou instale Android Platform Tools.")
        print(usb_status["message"])
        while not os.path.exists(local_adb) and not shutil.which("adb"):
            time.sleep(30)
        adb = local_adb if os.path.exists(local_adb) else shutil.which("adb")
    while True:
        try:
            devices = subprocess.run([adb, "devices"], capture_output=True, text=True, timeout=10, creationflags=extras.HIDE)
            serials = [line.split()[0] for line in devices.stdout.splitlines()[1:] if len(line.split()) >= 2 and line.split()[1] == "device"]
            if not serials:
                usb_status.update(available=False, message="ADB pronto; conecte e autorize o celular por USB.")
            else:
                results = []
                for serial in serials:
                    result = subprocess.run([adb, "-s", serial, "reverse", f"tcp:{PORT}", f"tcp:{USB_PORT}"], capture_output=True, text=True, timeout=15, creationflags=extras.HIDE)
                    results.append((serial, result.returncode, result.stderr.strip()))
                ok = all(code == 0 for _, code, _ in results)
                usb_status.update(available=ok, message="Conexão USB preparada." if ok else "Falha no ADB: " + "; ".join(err or serial for serial, code, err in results if code))
        except Exception as e:
            usb_status.update(available=False, message=f"ADB: {e}")
            print("USB:", e)
        time.sleep(3)

PT = {"arma": "gun|rifle|pistol", "mira": "crosshair|target", "granada": "grenade", "microfone": "mic", "pasta": "folder", "jogo": "game|controller",
      "som": "volume|speaker", "volume": "volume|speaker", "tela": "monitor|screen|display", "computador": "computer|monitor|computing", "camera": "camera|webcam",
      "câmera": "camera|webcam", "gravar": "record|film", "fone": "headphone", "caveira": "skull", "soldado": "soldier|helmet", "música": "music", "energia": "power", "internet": "web|world"}
library = {}

def icons(name):
    if name not in ("mdi", "game-icons"):
        raise ValueError("Biblioteca de ícones inválida")
    if name not in library:
        path = os.path.join(BASE, "icons", name + ".json")
        with open(path, encoding="utf-8") as f:
            library[name] = json.load(f)
    return library[name]

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"       # mantém a conexão aberta
    disable_nagle_algorithm = True      # envia sem esperar
    timeout = 30
    def log_message(self, *a): pass
    def url(self):
        return f"http://{extras.addresses()[0][0]}:{PORT}/?token={config['token']}"
    def out(self, code, body, kind="application/json"):
        if not isinstance(body, bytes): body = json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def local(self):
        host = self.headers.get("Host", "").split(":")[0]
        return self.server.server_port == PORT and self.client_address[0] == "127.0.0.1" and host in ("127.0.0.1", "localhost")
    def authed(self):
        t = parse_qs(urlparse(self.path).query).get("token", [""])[0]
        ok = secrets.compare_digest(t.encode(), config["token"].encode())
        if not self.local() and self.server.server_port == PORT:
            seen.update(ip=self.client_address[0], ok=ok, at=time.time())
        if not ok: time.sleep(1)
        return ok
    def do_GET(self):
        p = urlparse(self.path).path
        m = re.fullmatch(r"/icon/(mdi|game-icons)/([a-z0-9-]+)\.svg", p)
        if m:
            d = icons(m[1]); name = d.get("aliases", {}).get(m[2], {}).get("parent", m[2]); i = d["icons"].get(name)
            if not i: return self.out(404, {})
            svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {i.get("width", d.get("width", 16))} {i.get("height", d.get("height", 16))}">{i["body"]}</svg>'
            return self.out(200, svg.encode(), "image/svg+xml")
        if p == "/icons" and self.local():
            q = parse_qs(urlparse(self.path).query)
            name, term = q.get("set", ["mdi"])[0], q.get("q", [""])[0].strip().lower()
            if name not in ("mdi", "game-icons"): return self.out(404, {})
            words = PT.get(term, term.replace(" ", "-")).split("|")
            return self.out(200, [n for n in icons(name)["icons"] if any(w in n for w in words)][:150])
        if p == "/touch.png":
            with open(os.path.join(BASE, "web", "touch.png"), "rb") as f: return self.out(200, f.read(), "image/png")
        if p in ("/tiles.js", "/tiles.css", "/panels.js", "/call.js"):
            with open(os.path.join(BASE, "web", p[1:]), "rb") as f: return self.out(200, f.read(), "text/javascript" if p.endswith("js") else "text/css")
        m = re.fullmatch(r"/cover/((?:steam|epic|gog)_[\w-]+)", p)
        if m and (self.local() or self.authed()):
            path = os.path.join(extras.CAPAS, m[1] + ".jpg")
            if not os.path.exists(path): return self.out(404, {})
            with open(path, "rb") as f: return self.out(200, f.read(), "image/jpeg")
        if p in ("/", "/config.html"):
            if p == "/config.html" and not self.local(): return self.out(403, {})
            name = "deck.html" if p == "/" else "config.html"
            with open(os.path.join(BASE, "web", name), "rb") as f: return self.out(200, f.read(), "text/html")
        if p == "/config" and self.local(): return self.out(200, config)
        if p == "/health" and self.local():
            return self.out(200, {"app": "DeckPC", "version": VERSION, "build": BUILD_ID, "pid": os.getpid(), "electron": os.environ.get("DECK_ELECTRON") == "1"})
        if p == "/info" and self.local():
            url = self.url()
            discord_cfg = discordrpc.load()
            discord = {**discordrpc.state, "invite": discordrpc.invite_url(discord_cfg), "client_id": str(discord_cfg.get("id", ""))}
            return self.out(200, {"optimization": optimization, "url": url, "weather": weather.state, "version": VERSION, "device": {**seen, "ago": round(time.time() - seen["at"])} if seen else None, "others": [f"{ip} ({n})" for ip, n in extras.addresses()[1:]], "qr": segno.make(url).svg_data_uri(scale=5, light="#fff"), "autostart": cached_autostart(), "metrics": metrics, "fps": "lendo pelo RivaTuner" if extras.rtss() else fps_status, "mixer": audio.state, "states": states(), "discord": discord, "usb": usb_status, "sensors": sorted(sensors.items(), key=lambda s: s[1])})
        if p == "/cities" and self.local():
            try:
                query = parse_qs(urlparse(self.path).query).get("q", [""])[0]
                if len(query.strip()) < 2: return self.out(400, {"error": "Digite pelo menos 2 letras para buscar a cidade."})
                return self.out(200, weather.cities(query))
            except Exception as e:
                log_error("Busca de cidades")
                return self.out(502, {"error": "Não foi possível consultar o serviço de cidades. Verifique a conexão e tente novamente."})
        if p == "/scan" and self.local(): return self.out(200, {"games": extras.games(), "scenes": extras.scenes(), "programs": extras.programs(), "inputs": extras.inputs()})
        if p == "/data" and self.authed(): return self.out(200, {"version": VERSION, "optimization": optimization, "weather": weather.state, "states": states(), "mixer": audio.state, "discord": discordrpc.state, "pages": config["pages"], "theme": config.get("theme"), "notext": config.get("notext"), "metrics": {i["metric"]: metrics.get(i["metric"]) for p in config["pages"] for i in p["items"] if i.get("type") == "metric"}})
        self.out(403, {})
    def do_POST(self):
        global config
        p = urlparse(self.path).path
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            if p == "/config" and self.local() and self.headers.get("X-Deck") == "1":
                if not isinstance(body, dict) or not isinstance(body.get("pages"), list):
                    raise ValueError("A configuração recebida está em formato inválido.")
                config = {**body, "shortcut": config.get("shortcut")}; save(config); return self.out(200, {"saved": True})
            if p == "/mix" and self.headers.get("X-Deck") == "1" and (self.local() or self.authed()):
                kind = body.pop("kind", "")
                if kind not in ("mixer", "discord"):
                    raise ValueError("Tipo de painel inválido.")
                if kind == "mixer":
                    return self.out(503, {"error": audio.state.get("error", "Mixer indisponível")})
                discordrpc.commands.put(body)
                return self.out(200, {"queued": True})
            if p == "/discord" and self.local() and self.headers.get("X-Deck") == "1":
                if "bot" in body:
                    bot_info = discordrpc.set_bot(body["bot"])
                    return self.out(200, {"saved": True, "bot": bot_info, "invite": discordrpc.invite_url(discordrpc.load())})
                discordrpc.setup(body.get("id", ""), body.get("secret", ""))
                return self.out(200, {"saved": True, "invite": discordrpc.invite_url(discordrpc.load())})
            if p == "/city" and self.local() and self.headers.get("X-Deck") == "1":
                weather.choose(body); return self.out(200, {})
            if p == "/shortcut" and self.local() and self.headers.get("X-Deck") == "1":
                error = extras.shortcut()
                return self.out(400, {"error": error}) if error else self.out(200, {"created": True})
            if p == "/quit" and self.local() and self.headers.get("X-Deck") == "1":
                if os.environ.get("DECK_ELECTRON") == "1":
                    os.makedirs(extras.DATA, exist_ok=True)
                    with open(os.path.join(extras.DATA, "quit.request"), "w", encoding="utf-8") as f: f.write(str(time.time()))
                    return self.out(200, {"requested": True})
                self.out(200, {}); threading.Timer(0.3, os._exit, (0,)).start(); return
            if p == "/autostart" and self.local() and self.headers.get("X-Deck") == "1":
                return self.out(200, {"autostart": extras.autostart(bool(body["on"]))})
            if p == "/optimize" and (self.local() or self.authed()) and self.headers.get("X-Deck") == "1":
                with optimization_lock:
                    if not optimization["running"]:
                        optimization.update(running=True, done=False, result=None, message="Limpando temporários antigos com segurança...")
                        threading.Thread(target=optimize_worker, name="DeckOptimizer", daemon=True).start()
                return self.out(202, optimization)
            if p == "/press" and self.authed():
                item = config["pages"][body["page"]]["items"][body["item"]]
                if item.get("action") == "optimize":
                    with optimization_lock:
                        if not optimization["running"]:
                            optimization.update(running=True, done=False, result=None, message="Limpando temporários antigos com segurança...")
                            threading.Thread(target=optimize_worker, name="DeckOptimizer", daemon=True).start()
                    return self.out(202, optimization)
                run(item); return self.out(200, {})
            self.out(403, {})
        except Exception as e:
            print("Erro:", e); self.out(400, {"error": str(e)})

def make_shortcut():
    # O instalador administra os atalhos quando empacotado; no modo fonte, mantém o atalho legado.
    if getattr(sys, "frozen", False):
        return
    if config.get("shortcut") != BASE and not extras.shortcut():
        config["shortcut"] = BASE; save(config)

def tray(server):
    """O Electron administra a bandeja; o backend permanece vivo até o processo pai encerrá-lo."""
    if os.environ.get("DECK_ELECTRON") == "1":
        while True:
            time.sleep(3600)
    try:
        import pystray
        from PIL import Image
        def quit_app(icon):
            try: icon.stop()
            finally: os._exit(0)
        def open_desktop():
            try:
                if getattr(sys, "frozen", False):
                    subprocess.Popen([sys.executable, "--window"], creationflags=extras.HIDE)
                else:
                    subprocess.Popen([sys.executable, os.path.join(BASE, "desktop.py"), "--window"], creationflags=extras.HIDE)
            except Exception:
                log_error("abrir janela do Deck")
        menu = pystray.Menu(
            pystray.MenuItem("Abrir Deck PC", open_desktop, default=True),
            pystray.MenuItem("Encerrar", quit_app))
        icon_path = os.path.join(BASE, "deck.ico")
        tray_image = Image.open(icon_path).convert("RGBA")
        icon = pystray.Icon("DeckPC", tray_image, "Deck PC", menu)
        # run_detached inicia o loop nativo da bandeja sem prender o processo principal.
        # Se o Explorer reiniciar ou o loop da bandeja terminar, o servidor continua vivo.
        icon.run_detached()
    except Exception:
        log_error("bandeja do sistema")
    while True:
        time.sleep(3600)

def run_server():
    try:
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)  # o deck nunca disputa CPU com o jogo
    except Exception:
        pass
    # Captura exceções fatais e falhas nativas para diagnóstico, inclusive em execução sem console.
    os.makedirs(extras.DATA, exist_ok=True)
    log_stream = open(os.path.join(extras.DATA, "deck.log"), "a", encoding="utf-8", buffering=1)
    # O Electron inicia o backend sem console; redirecionar sempre garante logs úteis.
    if os.environ.get("DECK_ELECTRON") == "1" or getattr(sys, "frozen", False):
        sys.stdout = log_stream
        sys.stderr = log_stream
    else:
        if sys.stdout is None: sys.stdout = log_stream
        if sys.stderr is None: sys.stderr = log_stream
    try: faulthandler.enable(file=log_stream, all_threads=True)
    except Exception: pass
    def fatal_error(exc_type, exc, tb):
        traceback.print_exception(exc_type, exc, tb, file=log_stream)
        log_stream.flush()
    sys.excepthook = fatal_error
    server = Server(("0.0.0.0", PORT), H)
    wired = Server(("127.0.0.1", USB_PORT), H)
    jobs = ((collect, "métricas"), (presentmon, "PresentMon"), (usb, "USB"),
            (wired.serve_forever, "servidor USB"), (make_shortcut, "atalho"),
            (audio.run, "áudio"), (discordrpc.run, "Discord"), (watch_obs, "OBS"),
            (extras.firewall, "firewall"), (weather.run, "clima"),
            (server.serve_forever, "servidor HTTP"))
    for target, name in jobs:
        threading.Thread(target=resilient, args=(target, name), name="Deck-"+name, daemon=True).start()
    exe = os.path.join(BASE, "lhm", "LibreHardwareMonitor.exe")
    if os.path.exists(exe) and not any(p.info["name"] == "LibreHardwareMonitor.exe" for p in psutil.process_iter(["name"])):
        try: os.startfile(exe)
        except OSError as e: print("LibreHardwareMonitor:", e)
    # O servidor HTTP roda em thread supervisionada; a bandeja não derruba o serviço.
    tray(server)


if __name__ == "__main__":
    run_server()
