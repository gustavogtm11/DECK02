"""Integração oficial com o Discord por IPC/RPC e API HTTP do bot."""
import datetime
import json
import os
import queue
import struct
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid

import extras

FILE = os.path.join(extras.DATA, "discord.json")
RPC_REDIRECT_URI = "http://127.0.0.1"
BOT_PERMISSIONS = "1099542037510"
state = {
    "items": [], "rooms": [], "guilds": [], "active_call": None, "connected": False,
    "admin": False, "invite": "",
    "error": "Configure o Discord na tela de configuração do PC."
}
commands = queue.Queue()
want_login = False


def _log(message):
    try:
        os.makedirs(extras.DATA, exist_ok=True)
        with open(os.path.join(extras.DATA, "deck.log"), "a", encoding="utf-8") as f:
            f.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] Discord: {message}\n")
            traceback.print_exc(file=f)
    except Exception:
        pass


def load():
    try:
        with open(FILE, encoding="utf-8") as f:
            value = json.load(f)
            return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def save(cfg):
    os.makedirs(extras.DATA, exist_ok=True)
    temp = FILE + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, FILE)


def invite_url(cfg):
    client_id = str(cfg.get("id", "")).strip()
    if not client_id.isdigit():
        return ""
    query = urllib.parse.urlencode({
        "client_id": client_id,
        "scope": "bot",
        "permissions": BOT_PERMISSIONS,
    })
    return "https://discord.com/oauth2/authorize?" + query


def setup(client_id, secret):
    global want_login
    client_id, secret = str(client_id).strip(), str(secret).strip()
    if not client_id.isdigit():
        raise ValueError("O Client ID deve conter somente números.")
    if not secret:
        raise ValueError("Informe o Client Secret do aplicativo Discord.")
    cfg = load()
    cfg.update({"id": client_id, "secret": secret, "token": "", "refresh_token": "", "expires_at": 0})
    save(cfg)
    want_login = True
    state.update(connected=False, rooms=[], guilds=[], active_call=None, me=None, invite=invite_url(cfg),
                 error="Aguardando autorização no Discord...")


def _discord_http(cfg, method, path, body=None):
    token = str(cfg.get("bot", "")).strip()
    if not token:
        raise RuntimeError("Configure o token do bot na tela do PC.")
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        "https://discord.com/api/v10" + path,
        data,
        {"Authorization": "Bot " + token, "Content-Type": "application/json",
         "User-Agent": "DiscordBot (https://discord.com, 1.0)"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            raw = response.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:300]
        raise RuntimeError(f"Discord API ({e.code}): {detail or 'verifique as permissões do bot.'}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Não foi possível alcançar a API do Discord: {e.reason}") from e


def set_bot(token):
    token = str(token).strip()
    if not token:
        raise ValueError("Informe o token do bot.")
    # Valida o token antes de gravá-lo, para não exibir um falso sucesso.
    me = _discord_http({"bot": token}, "GET", "/users/@me")
    if not me.get("bot"):
        raise ValueError("O token informado pertence a uma conta de usuário, não a um bot.")
    cfg = load()
    cfg["bot"] = token
    save(cfg)
    state["admin"] = True
    return {"id": me.get("id"), "username": me.get("username")}


def bot(cfg, method, path, body=None):
    return _discord_http(cfg, method, path, body)


def moderate(cfg, guild, cmd):
    if not guild:
        raise RuntimeError("Entre em um servidor com o Discord antes de moderar.")
    act, member = cmd.get("act"), f"/guilds/{guild}/members/{cmd['id']}"
    if act in ("expel", "kick_server"):
        return bot(cfg, "DELETE", member)
    if act == "ban":
        return bot(cfg, "PUT", f"/guilds/{guild}/bans/{cmd['id']}", {})
    if act == "timeout":
        seconds = max(0, min(int(cmd.get("seconds", 0)), 2_419_200))
        until = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=seconds)
        return bot(cfg, "PATCH", member, {"communication_disabled_until": until.isoformat() if seconds else None})
    if act == "kick":  # desconecta da chamada de voz, não expulsa do servidor
        return bot(cfg, "PATCH", member, {"channel_id": None})
    if act == "move":
        channel = cmd.get("channel")
        if not channel:
            raise ValueError("Selecione o canal de destino.")
        return bot(cfg, "PATCH", member, {"channel_id": channel})
    if act == "smute":
        return bot(cfg, "PATCH", member, {"mute": bool(cmd.get("on"))})
    if act == "sdeaf":
        return bot(cfg, "PATCH", member, {"deaf": bool(cmd.get("on"))})
    raise RuntimeError("Ação de moderação desconhecida: " + str(act))


def read(pipe, n):
    if n < 0 or n > 8 * 1024 * 1024:
        raise OSError("Resposta RPC do Discord excedeu o limite esperado.")
    data = bytearray()
    while len(data) < n:
        part = pipe.read(n - len(data))
        if not part:
            raise OSError("Discord fechou a conexão RPC.")
        data.extend(part)
    return bytes(data)


def _write_all(pipe, packet):
    packet = memoryview(packet)
    while packet:
        written = pipe.write(packet)
        if not written:
            raise OSError("Discord encerrou o canal durante o envio RPC.")
        packet = packet[written:]


def send(pipe, op, payload):
    body = json.dumps(payload).encode("utf-8")
    _write_all(pipe, struct.pack("<II", op, len(body)) + body)


def receive(pipe):
    op, size = struct.unpack("<II", read(pipe, 8))
    payload = read(pipe, size)
    if op == 2:
        try: message = json.loads(payload).get("message", "Discord encerrou a conexão RPC.")
        except Exception: message = "Discord encerrou a conexão RPC."
        raise RuntimeError(message)
    if op == 3:
        _write_all(pipe, struct.pack("<II", 4, size) + payload)  # PONG ecoa o payload binário do PING
        return {"_rpc_ping": True}
    if op == 4:
        return {"_rpc_pong": True}
    if op != 1:
        raise OSError(f"Opcode RPC inesperado: {op}")
    return json.loads(payload)


def call(pipe, cmd, args):
    nonce = str(uuid.uuid4())
    send(pipe, 1, {"cmd": cmd, "args": args, "nonce": nonce})
    while True:
        msg = receive(pipe)
        if msg.get("nonce") != nonce:
            continue
        if msg.get("evt") == "ERROR":
            data = msg.get("data") or {}
            if not isinstance(data, dict): data = {"message": str(data)}
            code = data.get("code", "?")
            message = data.get("message", "erro sem descrição")
            raise RuntimeError(f"RPC Discord {code}: {message}")
        return msg.get("data") or {}


def connect(cfg):
    pipe = None
    for i in range(10):
        try:
            pipe = open(rf"\\?\pipe\discord-ipc-{i}", "r+b", buffering=0)
            break
        except OSError:
            continue
    if pipe is None:
        raise RuntimeError("Abra o aplicativo Discord no PC e tente novamente.")
    try:
        send(pipe, 0, {"v": 1, "client_id": cfg["id"]})
        ready = receive(pipe)
        if ready.get("evt") not in ("READY", None):
            raise RuntimeError("O Discord não concluiu o handshake RPC.")
        return pipe
    except Exception:
        pipe.close()
        raise


def _token_request(form):
    data = urllib.parse.urlencode(form).encode("utf-8")
    req = urllib.request.Request(
        "https://discord.com/api/oauth2/token", data,
        {"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "DeckPC (local, 1.0)"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:300]
        raise RuntimeError(f"Troca OAuth2 recusada pelo Discord ({e.code}): {detail}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Não foi possível alcançar o OAuth2 do Discord: {e.reason}") from e


def _store_token(cfg, token_data):
    cfg["token"] = token_data.get("access_token", "")
    cfg["refresh_token"] = token_data.get("refresh_token", cfg.get("refresh_token", ""))
    cfg["expires_at"] = time.time() + int(token_data.get("expires_in", 604800)) - 60
    if not cfg["token"]:
        raise RuntimeError("Discord não retornou um access_token.")
    save(cfg)


def refresh_token(cfg):
    refresh = cfg.get("refresh_token")
    if not refresh:
        raise RuntimeError("A autorização expirou. Clique em Conectar novamente.")
    try:
        data = _token_request({
            "client_id": cfg["id"], "client_secret": cfg["secret"],
            "grant_type": "refresh_token", "refresh_token": refresh,
        })
    except RuntimeError as e:
        if "invalid_grant" in str(e).lower():
            cfg.update({"token": "", "refresh_token": "", "expires_at": 0})
            save(cfg)
            raise RuntimeError("A autorização do Discord expirou ou foi revogada. Clique em Conectar novamente.") from e
        raise
    _store_token(cfg, data)


def login(pipe, cfg):
    global want_login
    if want_login:
        # Discord RPC AUTHORIZE não aceita redirect_uri. O redirect é usado
        # somente no POST de troca do código pelo token.
        want_login = False
        code_data = call(pipe, "AUTHORIZE", {
            "client_id": cfg["id"],
            "response_type": "code",
            "scopes": ["rpc", "identify", "rpc.voice.read", "rpc.voice.write"],
        })
        code = code_data.get("code")
        if not code:
            raise RuntimeError("Discord não retornou o código de autorização.")
        token_data = _token_request({
            "client_id": cfg["id"], "client_secret": cfg["secret"],
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": RPC_REDIRECT_URI,
        })
        _store_token(cfg, token_data)
    elif not cfg.get("token"):
        raise RuntimeError("Clique em Conectar para autorizar o Discord.")

    if cfg.get("expires_at") and time.time() >= float(cfg["expires_at"]):
        refresh_token(cfg)
    try:
        result = call(pipe, "AUTHENTICATE", {"access_token": cfg["token"]})
    except RuntimeError as e:
        if "4009" not in str(e) or not cfg.get("refresh_token"):
            raise
        refresh_token(cfg)
        result = call(pipe, "AUTHENTICATE", {"access_token": cfg["token"]})
    user = result.get("user") or {}
    if not user.get("id"):
        raise RuntimeError("O Discord não confirmou a identidade autorizada.")
    return user["id"]


def person(value, me):
    user, voice = value["user"], value.get("voice_state", {})
    image = f"https://cdn.discordapp.com/avatars/{user['id']}/{user['avatar']}.png?size=64" if user.get("avatar") else None
    return {
        "id": user["id"], "name": value.get("nick") or user.get("username", "Usuário"),
        "img": image, "self": user["id"] == me, "volume": round(value.get("volume", 100)),
        "mute": value.get("mute", False), "smute": voice.get("mute", False),
        "sdeaf": voice.get("deaf", False),
    }


def run():
    pipe = me = None
    note, until = "", 0
    while True:
        try:
            cmd = commands.get(timeout=1.5)
        except queue.Empty:
            cmd = None
        cfg = load()
        invite = invite_url(cfg)
        if not cfg.get("id"):
            if pipe:
                try: pipe.close()
                except OSError: pass
                pipe = None
            state.update(connected=False, rooms=[], guilds=[], active_call=None, me=None, admin=bool(cfg.get("bot")), invite="",
                         error="Informe o Client ID e o Client Secret do aplicativo Discord.")
            continue
        if pipe is None and not want_login and not cfg.get("token"):
            previous_error = state.get("error", "")
            if not previous_error or previous_error.startswith("Configure o Discord") or previous_error.startswith("Aguardando autorização"):
                previous_error = "Clique em Conectar para autorizar o Discord."
            state.update(connected=False, rooms=[], guilds=[], active_call=None, me=None, admin=bool(cfg.get("bot")), invite=invite,
                         error=previous_error)
            continue
        try:
            if pipe is None or want_login:
                if pipe:
                    pipe.close()
                pipe = connect(cfg)
                me = login(pipe, cfg)
            guilds = [{"id": g["id"], "name": g["name"]} for g in call(pipe, "GET_GUILDS", {}).get("guilds", [])]
            current = call(pipe, "GET_SELECTED_VOICE_CHANNEL", {}) or {}
            guild_ids = [g["id"] for g in guilds]
            guild = next((g for g in (cfg.get("guild"), current.get("guild_id")) if g in guild_ids), guild_ids[0] if guild_ids else None)
            if cmd:
                act = cmd.get("act")
                if act == "me":
                    call(pipe, "SET_VOICE_SETTINGS", {k: cmd[k] for k in ("mute", "deaf") if k in cmd})
                elif act == "leave":
                    call(pipe, "SELECT_VOICE_CHANNEL", {"channel_id": None})
                elif act == "guild":
                    guild = cmd["id"]
                    save({**cfg, "guild": guild})
                elif act:
                    try:
                        moderate(cfg, guild, cmd)
                    except Exception as e:
                        note, until = str(e), time.time() + 8
                elif "volume" in cmd or "mute" in cmd:
                    args = {"user_id": cmd["id"]}
                    if "volume" in cmd: args["volume"] = min(200, max(0, int(cmd["volume"])))
                    if "mute" in cmd: args["mute"] = bool(cmd["mute"])
                    call(pipe, "SET_USER_VOICE_SETTINGS", args)
            rooms = []
            channels = call(pipe, "GET_CHANNELS", {"guild_id": guild}).get("channels", []) if guild else []
            for channel in channels:
                if channel.get("type") in (2, 13):
                    full = call(pipe, "GET_CHANNEL", {"channel_id": channel["id"]})
                    users = [person(v, me) for v in full.get("voice_states", [])]
                    rooms.append({"id": channel["id"], "name": channel["name"], "users": users})
            mine = call(pipe, "GET_VOICE_SETTINGS", {})
            active_call = None
            current_id = current.get("id")
            if current_id:
                try:
                    active = call(pipe, "GET_CHANNEL", {"channel_id": current_id})
                    active_users = [person(v, me) for v in active.get("voice_states", [])]
                    active_call = {
                        "channel": active.get("name") or current.get("name") or "Canal de voz",
                        "guild": next((g["name"] for g in guilds if g["id"] == (active.get("guild_id") or current.get("guild_id"))), "Discord"),
                        "users": active_users,
                        "count": len(active_users),
                    }
                except Exception as call_error:
                    active_call = {"channel": current.get("name") or "Call ativa", "guild": "Discord", "users": [], "count": 0, "error": str(call_error)}
            state.update(
                connected=True, guilds=guilds, guild=guild, rooms=rooms, active_call=active_call,
                channel=current.get("name") or "Canais de voz", admin=bool(cfg.get("bot")),
                me={"mute": mine.get("mute", False), "deaf": mine.get("deaf", False)},
                invite=invite, error=note if time.time() < until else ("" if rooms else "Nenhum canal de voz encontrado no servidor selecionado."),
            )
        except Exception as e:
            state.update(connected=False, rooms=[], guilds=[], active_call=None, me=None, invite=invite,
                         admin=bool(cfg.get("bot")), error=f"Discord: {e}")
            _log(str(e))
            if pipe:
                try: pipe.close()
                except OSError: pass
            pipe = None
            time.sleep(2 if not cfg.get("token") else 4)
