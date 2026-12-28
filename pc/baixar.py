# Baixa os componentes oficiais usados para FPS, temperaturas e conexão USB Android.
import io, os, re, json, zipfile, urllib.request
B = os.path.dirname(os.path.abspath(__file__))

def get(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()

def latest_asset(repo, pattern):
    with urllib.request.urlopen(f"https://api.github.com/repos/{repo}/releases/latest", timeout=20) as r:
        release = json.load(r)
    asset = next(a["browser_download_url"] for a in release.get("assets", []) if re.match(pattern, a["name"]))
    return get(asset)

def ensure_presentmon():
    path = os.path.join(B, "PresentMon.exe")
    if not os.path.exists(path):
        data = latest_asset("GameTechDev/PresentMon", r"PresentMon-[\d.]+-x64\.exe$")
        with open(path, "wb") as f: f.write(data)

def ensure_lhm():
    path = os.path.join(B, "lhm")
    exe = os.path.join(path, "LibreHardwareMonitor.exe")
    if not os.path.exists(exe):
        data = latest_asset("LibreHardwareMonitor/LibreHardwareMonitor", r"LibreHardwareMonitor.*\.zip$")
        os.makedirs(path, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(data)) as z: z.extractall(path)

def ensure_adb():
    path = os.path.join(B, "platform-tools")
    exe = os.path.join(path, "adb.exe")
    required = [exe, os.path.join(path, "AdbWinApi.dll"), os.path.join(path, "AdbWinUsbApi.dll")]
    if not all(os.path.exists(item) for item in required):
        data = get("https://dl.google.com/android/repository/platform-tools-latest-windows.zip")
        os.makedirs(path, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            prefix = "platform-tools/"
            for item in z.infolist():
                if item.filename.startswith(prefix) and not item.is_dir():
                    relative = item.filename[len(prefix):]
                    if not relative or os.path.isabs(relative) or ".." in relative.split("/"):
                        continue
                    target = os.path.join(path, *relative.split("/"))
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with z.open(item) as src, open(target, "wb") as dst: dst.write(src.read())

for label, fn in (("PresentMon", ensure_presentmon), ("LibreHardwareMonitor", ensure_lhm), ("Android Platform Tools (ADB)", ensure_adb)):
    try:
        fn()
        print(label + ": pronto")
    except Exception as e:
        print("AVISO: não foi possível preparar " + label + ": " + str(e))
