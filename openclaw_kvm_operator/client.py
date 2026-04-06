from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import requests
from dotenv import load_dotenv


def load_operator_env() -> None:
    dotenv_path = os.getenv("PIKVM_ENV_FILE", "").strip()
    if dotenv_path:
        load_dotenv(dotenv_path=dotenv_path, override=False)
    else:
        load_dotenv(override=False)


load_operator_env()


def get_workspace_root() -> Path:
    return Path(os.getenv("PIKVM_WORKSPACE_ROOT", os.getcwd())).resolve()


def get_default_snapshot_path() -> str:
    return os.getenv("PIKVM_DEFAULT_SNAPSHOT_PATH", "tmp/kvm-latest.jpg")


def get_preview_max_width() -> int:
    return int(os.getenv("PIKVM_PREVIEW_MAX_WIDTH", "1600"))


def get_preview_max_height() -> int:
    return int(os.getenv("PIKVM_PREVIEW_MAX_HEIGHT", "900"))


def get_preview_quality() -> int:
    return int(os.getenv("PIKVM_PREVIEW_QUALITY", "90"))


class PiKVMClient:
    def __init__(self, base_url: str, username: str, password: str, verify_tls: bool, keymap: str) -> None:
        if not base_url:
            raise ValueError("PIKVM_BASE_URL is required")
        if not username:
            raise ValueError("PIKVM_USERNAME is required")
        if not password:
            raise ValueError("PIKVM_PASSWORD is required")

        self.base_url = base_url.rstrip("/")
        self.keymap = keymap or "en-us"
        self.session = requests.Session()
        self.session.verify = verify_tls
        self.session.headers.update(
            {
                "X-KVMD-User": username,
                "X-KVMD-Passwd": password,
                "User-Agent": "openclaw-kvm-operator/0.3",
            }
        )

    def _url(self, path: str, **query: Any) -> str:
        path = path if path.startswith("/") else f"/{path}"
        url = f"{self.base_url}{path}"
        clean_query = {k: v for k, v in query.items() if v is not None}
        if clean_query:
            url += "?" + urlencode(clean_query)
        return url

    def _request(self, method: str, path: str, *, expect_json: bool = True, **kwargs: Any):
        resp = self.session.request(method, self._url(path, **kwargs.pop("query", {})), timeout=30, **kwargs)
        if resp.status_code >= 400:
            detail = resp.text.strip()
            raise RuntimeError(f"PiKVM {method} {path} failed: {resp.status_code} {detail}")
        if expect_json:
            return resp.json()
        return resp

    def auth_check(self) -> dict[str, Any]:
        return self._request("GET", "/api/auth/check")

    def hid_state(self) -> dict[str, Any]:
        return self._request("GET", "/api/hid")

    def streamer_state(self) -> dict[str, Any]:
        return self._request("GET", "/api/streamer")

    def get_resolution(self) -> tuple[int, int]:
        data = self.streamer_state()
        result = data.get("result", {})
        streamer = result.get("streamer", {})
        source = streamer.get("source", {})
        resolution = source.get("resolution", {})
        width = int(resolution.get("width", 0) or 0)
        height = int(resolution.get("height", 0) or 0)
        if width <= 0 or height <= 0:
            raise RuntimeError("Could not determine PiKVM stream resolution")
        return width, height

    def snapshot(
        self,
        *,
        preview: bool,
        out_path: Path,
        max_width: int,
        max_height: int,
        quality: int,
        save: bool = False,
        load: bool = False,
    ) -> dict[str, Any]:
        width, height = self.get_resolution()
        query = {
            "preview": 1 if preview else 0,
            "preview_max_width": max_width if preview else None,
            "preview_max_height": max_height if preview else None,
            "preview_quality": quality if preview else None,
            "save": 1 if save else 0,
            "load": 1 if load else 0,
        }
        resp = self._request("GET", "/api/streamer/snapshot", expect_json=False, query=query)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(resp.content)
        meta = {
            "baseUrl": self.base_url,
            "sourceResolution": {"width": width, "height": height},
            "preview": preview,
            "previewMaxWidth": max_width if preview else None,
            "previewMaxHeight": max_height if preview else None,
            "previewQuality": quality if preview else None,
            "savedAtMs": int(time.time() * 1000),
        }
        out_path.with_suffix(out_path.suffix + ".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return meta

    def ocr(
        self,
        *,
        langs: str,
        left: int | None = None,
        top: int | None = None,
        right: int | None = None,
        bottom: int | None = None,
    ) -> str:
        query = {
            "ocr": 1,
            "ocr_langs": langs,
            "ocr_left": left,
            "ocr_top": top,
            "ocr_right": right,
            "ocr_bottom": bottom,
        }
        resp = self._request("GET", "/api/streamer/snapshot", expect_json=False, query=query)
        return resp.text

    def type_text(self, text: str, *, slow: bool, delay: float) -> dict[str, Any]:
        query = {
            "keymap": self.keymap,
            "slow": 1 if slow else 0,
            "delay": delay,
        }
        return self._request("POST", "/api/hid/print", data=text.encode("utf-8"), query=query)

    def shortcut(self, keys: str) -> dict[str, Any]:
        return self._request("POST", "/api/hid/events/send_shortcut", query={"keys": keys})

    def key(self, key: str, *, state: bool | None = None, finish: bool = True) -> dict[str, Any]:
        query = {"key": key, "finish": 1 if finish else 0}
        if state is not None:
            query["state"] = 1 if state else 0
        return self._request("POST", "/api/hid/events/send_key", query=query)

    def mouse_button(self, button: str, *, state: bool | None = None) -> dict[str, Any]:
        query = {"button": button}
        if state is not None:
            query["state"] = 1 if state else 0
        return self._request("POST", "/api/hid/events/send_mouse_button", query=query)

    def mouse_move(self, to_x: int, to_y: int) -> dict[str, Any]:
        return self._request("POST", "/api/hid/events/send_mouse_move", query={"to_x": to_x, "to_y": to_y})

    def mouse_relative(self, delta_x: int, delta_y: int) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/hid/events/send_mouse_relative",
            query={"delta_x": delta_x, "delta_y": delta_y},
        )

    def mouse_wheel(self, delta_x: int, delta_y: int) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/hid/events/send_mouse_wheel",
            query={"delta_x": delta_x, "delta_y": delta_y},
        )

    def set_connected(self, connected: bool) -> dict[str, Any]:
        return self._request("POST", "/api/hid/set_connected", query={"connected": 1 if connected else 0})

    def reset_hid(self) -> dict[str, Any]:
        return self._request("POST", "/api/hid/reset")

    def status(self) -> dict[str, Any]:
        width, height = self.get_resolution()
        return {
            "ok": True,
            "baseUrl": self.base_url,
            "workspaceRoot": str(get_workspace_root()),
            "resolution": {"width": width, "height": height},
            "auth": self.auth_check(),
            "hid": self.hid_state(),
            "streamer": self.streamer_state(),
        }


def getenv_required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required env var: {name}")
    return value


def getenv_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def make_client() -> PiKVMClient:
    return PiKVMClient(
        base_url=getenv_required("PIKVM_BASE_URL"),
        username=getenv_required("PIKVM_USERNAME"),
        password=getenv_required("PIKVM_PASSWORD"),
        verify_tls=getenv_bool("PIKVM_VERIFY_TLS", False),
        keymap=os.getenv("PIKVM_KEYMAP", "en-us").strip() or "en-us",
    )


def resolve_workspace_path(path_value: str | None = None) -> Path:
    candidate = Path(path_value or get_default_snapshot_path())
    if not candidate.is_absolute():
        candidate = get_workspace_root() / candidate
    resolved = candidate.resolve()
    try:
        resolved.relative_to(get_workspace_root())
    except ValueError as exc:
        raise ValueError(f"Output path must stay inside PIKVM_WORKSPACE_ROOT ({get_workspace_root()})") from exc
    return resolved


def norm_to_center_coords(x: float, y: float, width: int, height: int) -> tuple[int, int]:
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        raise ValueError("Normalized coordinates must be between 0.0 and 1.0")
    pixel_x = min(width - 1, max(0, round(x * (width - 1))))
    pixel_y = min(height - 1, max(0, round(y * (height - 1))))
    return pixel_x - (width // 2), pixel_y - (height // 2)


def capture_snapshot(
    client: PiKVMClient,
    *,
    out_path: str | None = None,
    full: bool = False,
    max_width: int | None = None,
    max_height: int | None = None,
    quality: int | None = None,
    save: bool = False,
    load: bool = False,
) -> dict[str, Any]:
    resolved = resolve_workspace_path(out_path)
    meta = client.snapshot(
        preview=not full,
        out_path=resolved,
        max_width=max_width or get_preview_max_width(),
        max_height=max_height or get_preview_max_height(),
        quality=quality or get_preview_quality(),
        save=save,
        load=load,
    )
    return {
        "ok": True,
        "path": str(resolved),
        "metaPath": str(resolved.with_suffix(resolved.suffix + ".json")),
        "meta": meta,
    }
