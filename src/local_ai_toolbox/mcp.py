from __future__ import annotations

import json
import sys
import threading
from typing import Any

from .cli import run_chat
from .mcp_media import MEDIA_TOOLS, call_media_tool
from .service import OperationCancelled, ToolboxError


SERVER_NAME = "local-ai-toolbox"
SERVER_VERSION = "0.1.0"
TOOL_NAME = "local_chat"
MODELS = ("qwen35-light",)
SHUTDOWN_SECONDS = 15
ALLOWED_ARGUMENTS = {"model", "prompt", "max_tokens", "image_paths", "thinking"}
WRITE_LOCK = threading.Lock()


def _valid_request_id(value: Any) -> bool:
    return isinstance(value, (str, int, float)) and not isinstance(value, bool)


def _send(message: dict[str, Any]) -> None:
    encoded = json.dumps(message, separators=(",", ":"), ensure_ascii=False)
    with WRITE_LOCK:
        sys.stdout.write(encoded + "\n")
        sys.stdout.flush()


def _rpc_result(request_id: Any, result: dict[str, Any]) -> None:
    _send({"jsonrpc": "2.0", "id": request_id, "result": result})


def _rpc_error(request_id: Any, code: int, message: str) -> None:
    _send({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})


def _text_result(text: str, is_error: bool = False) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def _tool_definition() -> dict[str, Any]:
    return {
        "name": TOOL_NAME,
        "title": "Local language and vision model",
        "description": (
            "Runs the pinned local model on this Mac. It never downloads a model or falls back to hosted inference. "
            "Image paths must be inside the MCP process working directory."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "model": {"type": "string", "enum": list(MODELS)},
                "prompt": {"type": "string", "minLength": 1, "maxLength": 40000},
                "max_tokens": {"type": "integer", "minimum": 1, "maximum": 1024},
                "image_paths": {
                    "type": "array",
                    "items": {"type": "string"},
                    "maxItems": 4,
                },
                "thinking": {"type": "boolean"},
            },
            "required": ["prompt"],
            "additionalProperties": False,
        },
    }


def _call_tool(arguments: Any, cancel_event: threading.Event) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        return _text_result("Tool arguments must be a JSON object.", True)
    unexpected = set(arguments) - ALLOWED_ARGUMENTS
    if unexpected:
        return _text_result(f"Unsupported tool arguments: {sorted(unexpected)}", True)
    prompt = arguments.get("prompt")
    if not isinstance(prompt, str):
        return _text_result("The prompt argument must be a string.", True)
    model = arguments.get("model", MODELS[0])
    if model not in MODELS:
        return _text_result(f"The model argument must be one of: {', '.join(MODELS)}.", True)
    max_tokens = arguments.get("max_tokens", 512)
    if type(max_tokens) is not int:
        return _text_result("The max_tokens argument must be an integer.", True)
    image_paths = arguments.get("image_paths", [])
    if not isinstance(image_paths, list) or not all(isinstance(path, str) for path in image_paths):
        return _text_result("The image_paths argument must be an array of strings.", True)
    thinking = arguments.get("thinking", False)
    if type(thinking) is not bool:
        return _text_result("The thinking argument must be a boolean.", True)
    try:
        output = run_chat(
            prompt=prompt,
            model_id=model,
            max_tokens=max_tokens,
            image_paths=image_paths,
            thinking=thinking,
            cancel_event=cancel_event,
        )
    except OperationCancelled:
        raise
    except ToolboxError as exc:
        return _text_result(str(exc), True)
    return _text_result(output)


def _call_media(name: str, arguments: Any, cancel_event: threading.Event) -> dict[str, Any]:
    try:
        paths = call_media_tool(name, arguments, cancel_event)
    except OperationCancelled:
        raise
    except (ToolboxError, OSError, ValueError) as exc:
        return _text_result(str(exc), True)
    return _text_result("\n".join(str(path) for path in paths))


def _handle_tool_request(request_id: Any, params: Any, cancel_event: threading.Event) -> None:
    if not isinstance(params, dict):
        _rpc_result(request_id, _text_result("Tool parameters must be a JSON object.", True))
        return
    if params.get("name") in MEDIA_TOOLS:
        _rpc_result(request_id, _call_media(params["name"], params.get("arguments", {}), cancel_event))
        return
    if params.get("name") != TOOL_NAME:
        _rpc_result(request_id, _text_result(f"Unknown tool: {params.get('name')!r}", True))
        return
    _rpc_result(request_id, _call_tool(params.get("arguments", {}), cancel_event))


def _request_worker(request_id: Any, params: Any, cancel_event: threading.Event) -> None:
    try:
        _handle_tool_request(request_id, params, cancel_event)
    except OperationCancelled:
        return
    except Exception as exc:
        _rpc_result(request_id, _text_result(f"Local tool failed: {exc}", True))


def _handle_message(message: Any, active: dict[Any, tuple[threading.Thread, threading.Event]]) -> None:
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        _rpc_error(None, -32600, "Invalid JSON-RPC request")
        return
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params", {})

    if method == "notifications/initialized" or method == "notifications/progress":
        return
    if method == "notifications/cancelled":
        if isinstance(params, dict):
            cancelled_id = params.get("requestId")
            if _valid_request_id(cancelled_id):
                active_request = active.get(cancelled_id)
                if active_request is not None:
                    active_request[1].set()
        return
    if request_id is None:
        return
    if not _valid_request_id(request_id):
        _rpc_error(None, -32600, "Request ID must be a string or number")
        return
    if method == "initialize":
        protocol_version = params.get("protocolVersion") if isinstance(params, dict) else None
        if not isinstance(protocol_version, str):
            protocol_version = "2024-11-05"
        _rpc_result(
            request_id,
            {
                "protocolVersion": protocol_version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "instructions": (
                    "Every tool runs on this Mac with pinned models and no hosted fallback. Use the media tools "
                    "for images, cutouts, speech, transcripts, subtitles and PDF reviews: they return file paths, "
                    "so the work stays out of your context. Paths must be inside this server's working directory."
                ),
            },
        )
        return
    if method == "ping":
        _rpc_result(request_id, {})
        return
    if method == "tools/list":
        _rpc_result(request_id, {"tools": [_tool_definition(), *(tool for tool, _ in MEDIA_TOOLS.values())]})
        return
    if method == "tools/call":
        if request_id in active:
            _rpc_error(request_id, -32600, "A request with this ID is already active")
            return
        cancel_event = threading.Event()
        worker = threading.Thread(
            target=_request_worker,
            args=(request_id, params, cancel_event),
            name=f"local-ai-mcp-{request_id}",
            daemon=True,
        )
        active[request_id] = (worker, cancel_event)
        worker.start()
        return
    _rpc_error(request_id, -32601, f"Method not found: {method}")


def main() -> int:
    active: dict[Any, tuple[threading.Thread, threading.Event]] = {}
    for raw_line in sys.stdin.buffer:
        if len(raw_line) > 1_000_000:
            _rpc_error(None, -32700, "Request exceeds the 1 MiB line limit")
            continue
        try:
            message = json.loads(raw_line)
        except (UnicodeDecodeError, json.JSONDecodeError):
            _rpc_error(None, -32700, "Invalid JSON")
            continue
        _handle_message(message, active)
        active = {
            request_id: item
            for request_id, item in active.items()
            if item[0].is_alive()
        }

    for _, cancel_event in active.values():
        cancel_event.set()
    for worker, _ in active.values():
        worker.join(timeout=SHUTDOWN_SECONDS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
