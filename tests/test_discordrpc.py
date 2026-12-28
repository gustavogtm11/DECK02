import json
import os
import pathlib
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pc"))
import discordrpc  # noqa: E402


class FakePipe:
    def __init__(self, incoming=b"", max_write=None):
        self.incoming = bytearray(incoming)
        self.outgoing = bytearray()
        self.max_write = max_write

    def read(self, size):
        part = self.incoming[:size]
        del self.incoming[:size]
        return bytes(part)

    def write(self, data):
        n = min(len(data), self.max_write or len(data))
        self.outgoing.extend(bytes(data[:n]))
        return n


class DiscordRpcTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        discordrpc.extras.DATA = self.temp.name
        discordrpc.FILE = os.path.join(self.temp.name, "discord.json")
        discordrpc.want_login = False

    def tearDown(self):
        discordrpc.want_login = False
        self.temp.cleanup()

    def test_authorize_omits_redirect_and_token_exchange_uses_it(self):
        calls = []

        def fake_call(_pipe, command, args):
            calls.append((command, dict(args)))
            if command == "AUTHORIZE":
                return {"code": "authorization-code"}
            if command == "AUTHENTICATE":
                return {"user": {"id": "123456789"}}
            raise AssertionError(command)

        def fake_token(form):
            calls.append(("TOKEN", dict(form)))
            return {"access_token": "access-token", "refresh_token": "refresh-token", "expires_in": 3600}

        cfg = {"id": "123456789012345678", "secret": "client-secret", "token": ""}
        discordrpc.want_login = True
        with patch.object(discordrpc, "call", side_effect=fake_call), patch.object(discordrpc, "_token_request", side_effect=fake_token):
            user_id = discordrpc.login(object(), cfg)

        authorize = next(args for name, args in calls if name == "AUTHORIZE")
        exchange = next(args for name, args in calls if name == "TOKEN")
        self.assertEqual(user_id, "123456789")
        self.assertEqual(authorize["response_type"], "code")
        self.assertNotIn("redirect_uri", authorize)
        self.assertEqual(exchange["redirect_uri"], "http://127.0.0.1")
        self.assertEqual(exchange["grant_type"], "authorization_code")
        self.assertEqual(cfg["token"], "access-token")
        self.assertEqual(cfg["refresh_token"], "refresh-token")

    def test_invite_url_contains_bot_scope_and_permissions(self):
        url = discordrpc.invite_url({"id": "123456789012345678"})
        query = parse_qs(urlparse(url).query)
        self.assertEqual(urlparse(url).netloc, "discord.com")
        self.assertEqual(query["client_id"], ["123456789012345678"])
        self.assertEqual(query["scope"], ["bot"])
        self.assertEqual(query["permissions"], [discordrpc.BOT_PERMISSIONS])

    def test_invalid_client_id_does_not_create_invite(self):
        self.assertEqual(discordrpc.invite_url({"id": "not-a-number"}), "")

    def test_bot_token_is_validated_before_saving(self):
        saved = []
        with patch.object(discordrpc, "_discord_http", return_value={"id": "42", "username": "DeckBot", "bot": True}), \
             patch.object(discordrpc, "load", return_value={"id": "123"}), \
             patch.object(discordrpc, "save", side_effect=lambda value: saved.append(dict(value))):
            info = discordrpc.set_bot("bot-token")
        self.assertEqual(info["username"], "DeckBot")
        self.assertEqual(saved[0]["bot"], "bot-token")

    def test_non_bot_token_is_rejected(self):
        with patch.object(discordrpc, "_discord_http", return_value={"id": "42", "username": "Human", "bot": False}):
            with self.assertRaisesRegex(ValueError, "não a um bot"):
                discordrpc.set_bot("user-token")

    def test_voice_disconnect_is_not_server_kick(self):
        with patch.object(discordrpc, "bot", return_value={}) as api:
            discordrpc.moderate({"bot": "token"}, "guild-id", {"act": "kick", "id": "member-id"})
        api.assert_called_once_with({"bot": "token"}, "PATCH", "/guilds/guild-id/members/member-id", {"channel_id": None})

    def test_server_expel_uses_delete_member_endpoint(self):
        with patch.object(discordrpc, "bot", return_value={}) as api:
            discordrpc.moderate({"bot": "token"}, "guild-id", {"act": "expel", "id": "member-id"})
        api.assert_called_once_with({"bot": "token"}, "DELETE", "/guilds/guild-id/members/member-id")

    def test_rpc_ping_is_echoed_as_pong_even_with_partial_writes(self):
        payload = b"ping-payload"
        incoming = struct.pack("<II", 3, len(payload)) + payload
        pipe = FakePipe(incoming, max_write=3)
        result = discordrpc.receive(pipe)
        self.assertEqual(result, {"_rpc_ping": True})
        op, size = struct.unpack("<II", pipe.outgoing[:8])
        self.assertEqual(op, 4)
        self.assertEqual(size, len(payload))
        self.assertEqual(bytes(pipe.outgoing[8:]), payload)

    def test_config_file_save_is_atomic_and_readable(self):
        config = {"id": "123", "secret": "secret", "token": "token"}
        discordrpc.save(config)
        self.assertEqual(discordrpc.load(), config)
        self.assertFalse(os.path.exists(discordrpc.FILE + ".tmp"))


    def test_revoked_refresh_token_clears_expired_credentials(self):
        cfg = {"id": "123", "secret": "secret", "token": "old-access", "refresh_token": "revoked", "expires_at": 1}
        saved = []
        with patch.object(discordrpc, "_token_request", side_effect=RuntimeError("OAuth2 (400): {\"error\":\"invalid_grant\"}")), \
             patch.object(discordrpc, "save", side_effect=lambda value: saved.append(dict(value))):
            with self.assertRaisesRegex(RuntimeError, "Clique em Conectar"):
                discordrpc.refresh_token(cfg)
        self.assertEqual(cfg["token"], "")
        self.assertEqual(cfg["refresh_token"], "")
        self.assertEqual(saved[-1]["expires_at"], 0)

    def test_electron_autostart_request_is_handed_to_main_process(self):
        extras = discordrpc.extras
        with patch.dict(os.environ, {"DECK_ELECTRON": "1"}, clear=False):
            self.assertTrue(extras.autostart())  # default preference on first run
            self.assertFalse(extras.autostart(False))
            with open(os.path.join(self.temp.name, "autostart.request"), encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"on": False})
            with open(os.path.join(self.temp.name, "autostart.json"), "w", encoding="utf-8") as f:
                json.dump({"enabled": False}, f)
            self.assertFalse(extras.autostart())

    def test_electron_shortcut_targets_the_desktop_executable(self):
        extras = discordrpc.extras
        with patch.dict(os.environ, {
            "DECK_ELECTRON": "1", "DECK_APP_EXE": sys.executable,
            "DECK_APP_ARGS": "", "DECK_APP_DIR": self.temp.name,
            "DECK_APP_ICON": sys.executable,
        }, clear=False), patch.object(extras.subprocess, "run", return_value=type("R", (), {"returncode": 0, "stderr": ""})()) as run:
            self.assertEqual(extras.shortcut(), "")
            env = run.call_args.kwargs["env"]
            self.assertEqual(env["DECK_EXE"], sys.executable)
            self.assertEqual(env["DECK_DIR"], self.temp.name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
