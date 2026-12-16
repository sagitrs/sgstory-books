"""Stdio-only room tools. No worker or control credentials."""

import json
import secrets
import sys

if __package__:
    from .transport import LIMIT, room_transport
else:
    from transport import LIMIT, room_transport

TOOLS = {
    "kp_get_inbox": "inbox",
    "kp_get_scenario": "scenario",
    "kp_roll_dice": "roll",
    "kp_publish_beats": "publish",
    "kp_reject_action": "reject",
    "kp_set_masks": "mask",
    "kp_update_notes": "notes",
}
FIELDS = {
    "roll": {"check": "object"},
    "publish": {"beats": "array", "replace": "boolean"},
    "reject": {"reason": "string"},
    "mask": {"worldVersion": "integer", "masks": "object"},
    "notes": {"notesRev": "integer", "patch": "object"},
}


def describe(name, op):
    fields = {}
    if op in FIELDS:
        fields = dict(
            epoch="integer",
            cmd_id="string",
            extra_cmd_ids="array",
            requestId="string",
            **FIELDS[op],
        )
    return dict(
        name=name,
        description="Room Keeper " + op,
        inputSchema=dict(
            type="object",
            additionalProperties=False,
            properties={k: dict(type=v) for k, v in fields.items()},
            required=[
                k for k in fields if k not in ("replace", "requestId", "extra_cmd_ids")
            ],
        ),
    )


def rpc(msg, call):
    method = msg.get("method")
    args = msg.get("params", {})
    if method == "initialize":
        return dict(
            protocolVersion=args.get("protocolVersion", "2024-11-05"),
            capabilities=dict(tools={}),
            serverInfo=dict(name="kp_game", version="2.0.0"),
        )
    if method == "ping":
        return {}
    if method == "tools/list":
        return dict(tools=[describe(n, o) for n, o in TOOLS.items()])
    if method != "tools/call":
        raise ValueError()
    op = TOOLS[args["name"]]
    body = None
    if op in FIELDS:
        body = args.get("arguments", {})
        body.setdefault("requestId", secrets.token_hex(16))
    try:
        data = call(op, body)
        return dict(
            content=[dict(type="text", text=json.dumps(data, ensure_ascii=False))],
            isError="error" in data,
        )
    except Exception:
        return dict(
            isError=True,
            content=[dict(type="text", text="Room operation failed. Refresh inbox.")],
        )


def main():
    call = room_transport()
    for line in iter(lambda: sys.stdin.buffer.readline(LIMIT + 1), b""):
        if len(line) > LIMIT:
            break
        response = dict(jsonrpc="2.0", id=None)
        try:
            msg = json.loads(line)
            if "id" not in msg:
                continue
            response["id"] = msg["id"]
            response["result"] = rpc(msg, call)
        except (ValueError, TypeError, KeyError, AttributeError):
            response["error"] = dict(code=-32600, message="Invalid request")
        print(json.dumps(response, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
