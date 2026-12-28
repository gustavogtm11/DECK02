import ctypes, os, re, sys, glob, json, base64, subprocess, urllib.request, urllib.parse
BASE = os.path.dirname(os.path.abspath(__file__))
HIDE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# os dados ficam fora da pasta do programa, para não sumirem ao atualizar
DATA = os.environ.get("DECK_DATA_DIR") or os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "DeckPC")

def migrate():
    """Na primeira vez, traz a configuração mais completa de uma versão anterior."""
    os.makedirs(DATA, exist_ok=True)
    home = os.path.expanduser("~")
    roots = [os.path.dirname(os.path.dirname(BASE)), *[os.path.join(home, d) for d in ("Desktop", "Downloads", "Documents", r"OneDrive\Desktop")]]
    found = [p for r in roots for depth in ("", "*") for p in glob.glob(os.path.join(r, "deck*", depth, "pc", "config.json"))]
    found.append(os.path.join(BASE, "config.json"))
    def size(p):
        try: return sum(1 + len(g["items"]) for g in json.loads(read(p))["pages"])
        except Exception: return 0
    target, best = os.path.join(DATA, "config.json"), max(found, key=size)
    if not os.path.exists(target) and size(best):
        with open(target, "w", encoding="utf-8") as f: f.write(read(best))
        print("Configuração recuperada de", best)

def read(p):
    with open(p, encoding="utf-8-sig", errors="ignore") as f: return f.read()

def reg(hive, key, name):
    import winreg
    with winreg.OpenKey(getattr(winreg, hive), key) as k: return winreg.QueryValueEx(k, name)[0]

def steam():
    root = reg("HKEY_CURRENT_USER", r"Software\Valve\Steam", "SteamPath")
    libs = {root, *[p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', read(root + "/steamapps/libraryfolders.vdf"))]}
    for lib in libs:
        for f in glob.glob(lib + "/steamapps/appmanifest_*.acf"):
            d = dict(re.findall(r'"(appid|name)"\s+"([^"]*)"', read(f)))
            if "Steamworks" not in d.get("name", "Steamworks"): yield d["name"], "steam://rungameid/" + d["appid"], "steam_" + d["appid"]

def epic():
    base = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
    for f in glob.glob(base + r"\Epic\EpicGamesLauncher\Data\Manifests\*.item"):
        d = json.loads(read(f))
        ident = "%3A".join(d[k] for k in ("CatalogNamespace", "CatalogItemId", "AppName"))
        yield d["DisplayName"], f"com.epicgames.launcher://apps/{ident}?action=launch&silent=true", "epic_" + d["CatalogItemId"]

def gog():
    import winreg
    key = r"SOFTWARE\WOW6432Node\GOG.com\Games"
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
        for i in range(winreg.QueryInfoKey(k)[0]):
            sub = key + "\\" + winreg.EnumKey(k, i)
            yield reg("HKEY_LOCAL_MACHINE", sub, "gameName"), reg("HKEY_LOCAL_MACHINE", sub, "exe"), "gog_" + winreg.EnumKey(k, i)

CAPAS = os.path.join(DATA, "capas")
CDN = "https://cdn.cloudflare.steamstatic.com/steam/apps/{}/library_600x900.jpg"

def fetch(url):
    with urllib.request.urlopen(url, timeout=5) as r: return r.read()

def epic_art(item):
    base = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
    for g in json.loads(base64.b64decode(read(base + r"\Epic\EpicGamesLauncher\Data\Catalog\catcache.bin"))):
        if g.get("id") == item:
            return next(i["url"] for i in g["keyImages"] if i["type"] == "DieselGameBoxTall")

def by_name(name):
    """Procura na loja Steam um jogo com exatamente o mesmo nome."""
    norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    found = json.loads(fetch("https://store.steampowered.com/api/storesearch/?l=english&cc=us&term=" + urllib.parse.quote(name)))
    return next(CDN.format(i["id"]) for i in found["items"] if norm(i["name"]) == norm(name))

def cover(key, name):
    path = os.path.join(CAPAS, key + ".jpg")
    if os.path.exists(path): return True
    kind, ident = key.split("_", 1)
    data = None
    try:
        if kind == "steam":
            cache = reg("HKEY_CURRENT_USER", r"Software\Valve\Steam", "SteamPath") + "/appcache/librarycache/"
            local = glob.glob(cache + ident + "/**/library_600x900*.jpg", recursive=True) + glob.glob(cache + ident + "_library_600x900.jpg")
            if local:
                with open(local[0], "rb") as f: data = f.read()
    except Exception: pass
    sources = {"steam": lambda: CDN.format(ident), "epic": lambda: epic_art(ident)}
    for source in (sources.get(kind), lambda: by_name(name)):
        if data: break
        try: data = fetch(source())
        except Exception: pass
    if not data: return False
    os.makedirs(CAPAS, exist_ok=True)
    with open(path, "wb") as f: f.write(data)
    return True

def games():
    found = {}
    for source in (steam, epic, gog):
        try:
            for name, value, key in source(): found[name] = (value, key)
        except Exception as e: print(source.__name__, "não encontrado:", e)
    return [{"label": n, "value": v, "img": k if cover(k, n) else None} for n, (v, k) in sorted(found.items())]

def obs(command=None, data=None):
    """Usa o servidor WebSocket do próprio OBS; porta e senha vêm da configuração dele."""
    import obsws_python
    c = json.loads(read(os.path.join(os.environ["APPDATA"], "obs-studio", "plugin_config", "obs-websocket", "config.json")))
    cl = obsws_python.ReqClient(host="127.0.0.1", port=c.get("server_port", 4455), password=c.get("server_password", ""), timeout=2)
    try: return cl.send(command, data, raw=True)
    finally: cl.disconnect()

def scenes():
    try: return [s["sceneName"] for s in obs("GetSceneList")["scenes"]]
    except Exception: return []

def programs():
    """Todos os programas do menu Iniciar, inclusive os da Microsoft Store."""
    try:
        ps = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; ConvertTo-Json @(Get-StartApps)"
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, encoding="utf-8", timeout=30, creationflags=HIDE).stdout
        return sorted(({"label": a["Name"], "value": a["AppID"]} for a in json.loads(out)), key=lambda a: a["label"].lower())
    except Exception as e:
        print("Programas:", e); return []

def inputs():
    try: return [i["inputName"] for i in obs("GetInputList")["inputs"]]
    except Exception: return []

def rtss():
    """FPS pelo RivaTuner (vem com o MSI Afterburner), se estiver aberto: {pid: fps}."""
    try:
        k = ctypes.windll.kernel32
        k.OpenFileMappingW.restype = k.MapViewOfFile.restype = ctypes.c_void_p
        k.MapViewOfFile.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_size_t]
        k.UnmapViewOfFile.argtypes = k.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k.OpenFileMappingW(4, False, "RTSSSharedMemoryV2")
        if not h: return {}
        view = k.MapViewOfFile(h, 4, 0, 0, 0)
        try:
            u = lambda off: ctypes.c_uint32.from_address(view + off).value
            if not view or u(0) != 0x52545353: return {}
            size, start, count, now, found = u(8), u(12), u(16), k.GetTickCount(), {}
            for i in range(count):
                e = start + i * size
                pid, t0, t1, n = u(e), u(e + 268), u(e + 272), u(e + 276)
                if pid and t1 > t0 and (now - t1) % 2**32 < 2000: found[pid] = round(1000 * n / (t1 - t0))
            return found
        finally:
            if view: k.UnmapViewOfFile(view)
            k.CloseHandle(h)
    except Exception: return {}

def shortcut():
    """Cria um atalho para o aplicativo certo: Electron no desktop, Python no modo legado."""
    if os.environ.get("DECK_ELECTRON") == "1":
        target = os.environ.get("DECK_APP_EXE", "")
        if not target or not os.path.exists(target):
            return "Executável do Deck PC (Electron) não foi localizado."
        args = os.environ.get("DECK_APP_ARGS", "")
        workdir = os.environ.get("DECK_APP_DIR") or os.path.dirname(target)
        icon = os.environ.get("DECK_APP_ICON") or target
    elif getattr(sys, "frozen", False):
        target, args, workdir = sys.executable, "--window", os.path.dirname(sys.executable)
        icon = os.path.join(BASE, "deck.ico")
    else:
        target = sys.executable.replace("python.exe", "pythonw.exe")
        args = f'"{os.path.join(BASE, "desktop.py")}"'
        workdir, icon = BASE, os.path.join(BASE, "deck.ico")
    env = {**os.environ, "DECK_EXE": target, "DECK_ARGS": args, "DECK_DIR": workdir, "DECK_ICON": icon}
    ps = ("$ErrorActionPreference='Stop';$d=[Environment]::GetFolderPath('Desktop');"
          "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Deck PC.lnk'));"
          "$s.TargetPath=$env:DECK_EXE;$s.Arguments=$env:DECK_ARGS;"
          "$s.WorkingDirectory=$env:DECK_DIR;$s.IconLocation=$env:DECK_ICON;$s.Save()")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, capture_output=True, text=True, errors="ignore", timeout=30, creationflags=HIDE)
        return "" if r.returncode == 0 else r.stderr.strip()[:300] or "falha no PowerShell"
    except Exception as e:
        return str(e)

def firewall():
    """Libera somente o servidor do Deck para dispositivos da rede local."""
    if os.name != "nt" or not ctypes.windll.shell32.IsUserAnAdmin():
        return False
    program = os.path.abspath(sys.executable)
    rule = "Deck PC v21 - Rede local"
    def netsh(*args):
        return subprocess.run(
            ["netsh", "advfirewall", "firewall", *args],
            capture_output=True, text=True, errors="ignore", timeout=20,
            creationflags=HIDE
        ).returncode == 0
    # Remove a regra antiga do instalador anterior e recria uma regra explícita.
    netsh("delete", "rule", f"name={rule}")
    netsh("delete", "rule", "name=Deck PC")
    return netsh(
        "add", "rule", f"name={rule}", "dir=in", "action=allow",
        f"program={program}", "protocol=TCP", "localport=8765",
        "remoteip=localsubnet", "profile=any", "enable=yes"
    )

def stop_old():
    """Encerra qualquer Deck PC aberto, inclusive de pastas antigas."""
    import psutil
    for p in psutil.process_iter(["name", "cmdline"]):
        try:
            if p.pid == os.getpid() or not (p.info["name"] or "").lower().startswith("python"): continue
            for arg in p.info["cmdline"] or []:
                if arg.endswith("server.py"):
                    path = arg if os.path.isabs(arg) else os.path.join(p.cwd(), arg)
                    if os.path.exists(os.path.join(os.path.dirname(path), "web", "deck.html")):
                        p.kill(); p.wait(5); print("Encerrada a versão aberta em", os.path.dirname(path))
        except Exception as e: print("Não consegui encerrar um processo:", e)

def addresses():
    """IPs do PC na rede, deixando adaptadores virtuais e VPNs por último."""
    import psutil, socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("8.8.8.8", 80)); main = s.getsockname()[0]
    except OSError: main = ""
    finally: s.close()
    up, found = psutil.net_if_stats(), []
    for name, list_ in psutil.net_if_addrs().items():
        for a in list_:
            if a.family == socket.AF_INET and name in up and up[name].isup and not a.address.startswith(("127.", "169.254.")):
                virtual = any(w in name.lower() for w in ("virtual", "vethernet", "vmware", "vpn", "hamachi", "radmin", "tailscale", "zerotier", "wsl", "bluetooth"))
                found.append((virtual, not a.address.startswith("192.168."), a.address != main, a.address, name))
    return [(ip, name) for *_, ip, name in sorted(found)] or [(main or "127.0.0.1", "rede")]

def autostart(on=None):
    # No desktop Electron, a caixa antiga continua sincronizada com a preferência do shell.
    if os.environ.get("DECK_ELECTRON") == "1":
        preference = os.path.join(DATA, "autostart.json")
        if on is None:
            try:
                with open(preference, encoding="utf-8") as f: return bool(json.load(f).get("enabled", True))
            except Exception: return True
        request = os.path.join(DATA, "autostart.request")
        temp = request + ".tmp"
        try:
            os.makedirs(DATA, exist_ok=True)
            with open(temp, "w", encoding="utf-8") as f: json.dump({"on": bool(on)}, f)
            os.replace(temp, request)
            return bool(on)
        except Exception as e:
            raise RuntimeError("Não foi possível solicitar a alteração da inicialização automática: " + str(e)) from e
    task = ["schtasks", "/tn", "DeckPC"]
    try:
        if on is not None:
            if getattr(sys, "frozen", False):
                command = f'"{sys.executable}" --background'
            else:
                command = f'"{sys.executable}" "{os.path.join(BASE, "desktop.py")}" --background'
            args = ["/create", "/f", "/sc", "onlogon", "/rl", "highest", "/tr", command] if on else ["/delete", "/f"]
            subprocess.run(task + args, capture_output=True, check=True, creationflags=HIDE)
        return subprocess.run(task + ["/query"], capture_output=True, creationflags=HIDE).returncode == 0
    except Exception: return False


def optimize_temp():
    """Limpa temporários antigos sem tocar em caches de jogos, shaders ou navegadores."""
    import tempfile, time, shutil
    now = time.time()
    roots = {os.path.abspath(tempfile.gettempdir())}
    local = os.environ.get("LOCALAPPDATA")
    if local:
        roots.add(os.path.abspath(os.path.join(local, "Temp")))
    windir = os.environ.get("WINDIR", r"C:\Windows")
    if ctypes.windll.shell32.IsUserAnAdmin():
        roots.add(os.path.abspath(os.path.join(windir, "Temp")))
    removed_files = removed_dirs = freed = skipped = 0
    cutoff = now - 24 * 60 * 60  # não mexe em arquivos temporários recém-criados
    for root in roots:
        if not os.path.isdir(root):
            continue
        root_real = os.path.realpath(root)
        for current, dirs, files in os.walk(root, topdown=False, followlinks=False):
            # Não segue links/junções para fora das pastas temporárias.
            dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(current, d))]
            for name in files:
                path = os.path.join(current, name)
                try:
                    if os.path.islink(path):
                        continue
                    st = os.stat(path, follow_symlinks=False)
                    if st.st_mtime > cutoff or not os.path.realpath(path).startswith(root_real + os.sep):
                        skipped += 1
                        continue
                    size = st.st_size
                    os.remove(path)
                    removed_files += 1
                    freed += size
                    time.sleep(0.001)  # cede pequenos intervalos ao jogo e aos demais programas
                except (OSError, PermissionError):
                    skipped += 1
            if current != root:
                try:
                    os.rmdir(current)
                    removed_dirs += 1
                except OSError:
                    pass
    return {"files": removed_files, "dirs": removed_dirs, "bytes": freed, "skipped": skipped}
