"""Coding-Plan `agy` runner for story-books Option A Worker.

Bridges the worker's inherited `STORYBOOKS_CHANNEL_FD` to a private `0600`
Unix domain socket inside the isolated `0700` turn workspace so `agy`'s child
MCP process (`kp_mcp_server.py`) works with ZERO TCP/UDP listening ports and
ZERO access to tunnel/control/room tokens.
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

LIMIT = 2**20


def _serve_unix_bridge(sock_path: Path, upstream_fd: int, stop: threading.Event):
    upstream = socket.socket(fileno=upstream_fd)
    upstream.settimeout(45)
    up_reader = upstream.makefile("rb")
    up_lock = threading.Lock()

    if sock_path.exists():
        sock_path.unlink()
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(str(sock_path))
    os.chmod(sock_path, 0o600)
    srv.listen(4)
    srv.settimeout(0.5)

    def handle_client(conn):
        with conn, conn.makefile("rb") as reader:
            while not stop.is_set():
                line = reader.readline(LIMIT + 1)
                if not line or len(line) > LIMIT:
                    return
                with up_lock:
                    upstream.sendall(line)
                    reply = up_reader.readline(LIMIT + 1)
                if not reply:
                    return
                conn.sendall(reply)

    try:
        while not stop.is_set():
            try:
                conn, _ = srv.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            threading.Thread(target=handle_client, args=(conn,), daemon=True).start()
    finally:
        srv.close()
        upstream.close()
        if sock_path.exists():
            sock_path.unlink()


def provision_agy_workspace(work_dir: Path, sock_path: Path):
    plugin_dir = work_dir / ".agents" / "plugins" / "kp_game"
    plugin_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    mcp_script = os.environ["STORYBOOKS_MCP_SERVER"]
    mcp_cfg = {
        "mcpServers": {
            "kp_game": {
                "command": sys.executable,
                "args": ["-B", mcp_script],
                "env": {
                    "PYTHONPATH": os.environ.get("PYTHONPATH", ""),
                    "STORYBOOKS_CHANNEL_UNIX": str(sock_path),
                    "STORYBOOKS_ROOM_CODE": os.environ["STORYBOOKS_ROOM_CODE"],
                    "STORYBOOKS_SERVER_URL": os.environ["STORYBOOKS_SERVER_URL"],
                },
            }
        }
    }
    cfg_path = plugin_dir / "mcp_config.json"
    cfg_path.write_text(json.dumps(mcp_cfg, ensure_ascii=False, indent=2), "utf8")
    os.chmod(cfg_path, 0o600)

    manifest_path = plugin_dir / "plugin.json"
    manifest_path.write_text(json.dumps({"name": "kp_game"}, indent=2), "utf8")
    os.chmod(manifest_path, 0o600)

    settings = {
        "permissions": {
            "deny": [
                "command(*)",
                "write_file(*)",
                "mcp(paseo/*)",
            ],
            "allow": [
                "mcp(kp_game)",
                "mcp(kp_game/*)",
                "mcp(kp_game_kp_game)",
                "mcp(kp_game_kp_game/*)",
                f"read_file({work_dir / 'AGENTS.md'})",
            ],
        }
    }
    settings_path = work_dir / "locked_settings.json"
    if settings_path.exists():
        os.chmod(settings_path, 0o600)
    settings_path.write_text(json.dumps(settings, ensure_ascii=False, indent=2), "utf8")
    os.chmod(settings_path, 0o400)
    return settings_path


def main():
    work_dir = Path.cwd().resolve()
    fd = int(os.environ["STORYBOOKS_CHANNEL_FD"])
    sock_dir = Path(tempfile.mkdtemp(prefix="sb-", dir="/tmp"))
    os.chmod(sock_dir, 0o700)
    sock_path = sock_dir / "m.sock"
    stop = threading.Event()
    bridge = threading.Thread(
        target=_serve_unix_bridge, args=(sock_path, fd, stop), daemon=True
    )
    bridge.start()

    # Wait briefly for Unix socket bind
    deadline = time.monotonic() + 3.0
    while not sock_path.exists() and time.monotonic() < deadline:
        time.sleep(0.02)

    try:
        settings_path = provision_agy_workspace(work_dir, sock_path)
        state_path = work_dir / "runner_state.json"
        state = (
            json.loads(state_path.read_text("utf8")) if state_path.exists() else {}
        )
        room = os.environ["STORYBOOKS_ROOM_CODE"]
        gen = os.environ.get("STORYBOOKS_GENERATION", "1")
        epoch = os.environ.get("STORYBOOKS_EPOCH", "0")
        agy_bin = (
            os.environ.get("STORYBOOKS_AGY_BIN")
            or shutil.which("agy")
            or "/home/paseo/validation/bin/agy"
        )
        model = os.environ.get("STORYBOOKS_MODEL", "gemini-4-neon-medium")
        timeout_sec = int(os.environ.get("STORYBOOKS_TURN_TIMEOUT_SEC", "120"))

        prompt = (
            f"桌号 {room}（第 {gen} 局，epoch={epoch}）收到新的玩家行动。"
            "请严格遵循工作区 AGENTS.md 守秘人手册："
            "先调用 kp_get_inbox 与 kp_get_scenario（如尚未读取）获取当前 epoch、所有待裁定指令与剧本参考；"
            "如有检定需要请先调用 kp_roll_dice，然后调用 kp_publish_beats 或 kp_reject_action 完成裁定。"
            "请以简体中文叙事，严格遵守防剧透原则。"
        )
        cmd = [
            agy_bin,
            "-p",
            prompt,
            "--model",
            model,
            "--settings",
            str(settings_path),
            "--sandbox",
            "--output-format",
            "json",
            "--print-timeout",
            f"{timeout_sec}s",
        ]
        if state.get("conversation_id"):
            cmd.extend(["--conversation", state["conversation_id"]])

        child_env = {
            k: v
            for k, v in os.environ.items()
            if k
            in (
                "PATH",
                "HOME",
                "TMPDIR",
                "LANG",
                "HTTP_PROXY",
                "HTTPS_PROXY",
                "ALL_PROXY",
                "NO_PROXY",
                "http_proxy",
                "https_proxy",
                "all_proxy",
                "no_proxy",
            )
        }
        proc = subprocess.run(
            cmd,
            cwd=work_dir,
            env=child_env,
            capture_output=True,
            text=True,
            timeout=timeout_sec + 20,
        )
        lines = [ln for ln in (proc.stdout or "").splitlines() if ln.strip()]
        if lines:
            try:
                parsed = json.loads(lines[-1])
                if parsed.get("conversation_id"):
                    state["conversation_id"] = parsed["conversation_id"]
                    state_path.write_text(json.dumps(state, indent=2), "utf8")
                    os.chmod(state_path, 0o600)
            except ValueError:
                pass
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr or proc.stdout or "agy runner failed\n")
            sys.exit(proc.returncode)
    finally:
        stop.set()
        bridge.join(timeout=2)
        shutil.rmtree(sock_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
