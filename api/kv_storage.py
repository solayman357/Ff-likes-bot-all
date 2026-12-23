"""Free external persistent storage adapter for Render Free plan.
Uses Cloudflare KV (free tier: 100k reads/day, 1k writes/day).
One namespace per repo for strict isolation.
All writes are versioned with a timestamp for staleness detection.
"""
import os
import json
import time
import requests

KV_ENABLED = os.getenv("KV_STORAGE_ENABLED", "false").lower() == "true"
KV_API_URL = os.getenv("KV_API_URL", "https://api.cloudflare.com/client/v4")
KV_ACCOUNT_ID = os.getenv("KV_ACCOUNT_ID", "")
KV_NAMESPACE_ID = os.getenv("KV_NAMESPACE_ID", "")
KV_API_TOKEN = os.getenv("KV_API_TOKEN", "")

KV_WRITE_VERSION = 1


def _kv_headers():
    return {
        "Authorization": f"Bearer {KV_API_TOKEN}",
        "Content-Type": "application/json",
    }


def _kv_key_path(key):
    if KV_NAMESPACE_ID:
        return f"{KV_API_URL}/accounts/{KV_ACCOUNT_ID}/storage/kv/namespaces/{KV_NAMESPACE_ID}/keys/{key}"
    return f"{KV_API_URL}/accounts/{KV_ACCOUNT_ID}/storage/kv/keys/{key}"


def _serialize(data):
    """Wrap data with version and timestamp for staleness detection."""
    return json.dumps({
        "v": KV_WRITE_VERSION,
        "ts": time.time(),
        "data": data,
    }, ensure_ascii=False)


def _deserialize(raw):
    """Unwrap versioned data. Returns (data, version, timestamp) or (None, 0, 0)."""
    try:
        obj = json.loads(raw) if isinstance(raw, str) else raw
        if not isinstance(obj, dict):
            return None, 0, 0
        if obj.get("v") != KV_WRITE_VERSION:
            return None, obj.get("v", 0), obj.get("ts", 0)
        return obj.get("data"), obj.get("v", 0), obj.get("ts", 0)
    except Exception:
        return None, 0, 0


def kv_get(key):
    """Read a raw serialized value from Cloudflare KV.
    Returns (raw_serialized_string, version, timestamp) or (None, 0, 0).
    The caller is responsible for _deserialize() on the raw string."""
    if not KV_ENABLED or not KV_API_TOKEN or not KV_ACCOUNT_ID:
        return None, 0, 0
    try:
        resp = requests.get(_kv_key_path(key), headers=_kv_headers(), timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("success"):
                raw = data.get("result", {}).get("value")
                if raw is not None:
                    _, ver, ts = _deserialize(raw)
                    return raw, ver, ts
        return None, 0, 0
    except Exception:
        return None, 0, 0


def kv_put(key, value):
    """Write a versioned value to Cloudflare KV. Returns True on success, False otherwise."""
    if not KV_ENABLED or not KV_API_TOKEN or not KV_ACCOUNT_ID:
        return False
    try:
        resp = requests.put(
            _kv_key_path(key),
            headers=_kv_headers(),
            json={"value": _serialize(value)},
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            return data.get("success", False)
        return False
    except Exception:
        return False


def kv_delete(key):
    """Delete a key from Cloudflare KV. Returns True on success."""
    if not KV_ENABLED or not KV_API_TOKEN or not KV_ACCOUNT_ID:
        return False
    try:
        resp = requests.delete(_kv_key_path(key), headers=_kv_headers(), timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            return data.get("success", False)
        return False
    except Exception:
        return False


def kv_read_json(path):
    """Read JSON from KV if enabled (versioned), else fall back to local file.
    Returns (data, source) where source is 'kv' or 'local' or None."""
    if KV_ENABLED:
        key = os.path.basename(path)
        raw, ver, ts = kv_get(key)
        if raw is not None:
            data, ver, ts = _deserialize(raw)
            if data is not None:
                return data, "kv"
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f), "local"
    except Exception:
        return None, None


def kv_write_json(path, data):
    """Write JSON to KV if enabled (versioned), and always keep local copy as cache.
    Returns True if local write succeeded (KV write may fail silently)."""
    ser = json.dumps(data, ensure_ascii=False)
    if KV_ENABLED:
        key = os.path.basename(path)
        kv_put(key, ser)
    try:
        d = os.path.dirname(path) or "."
        os.makedirs(d, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(ser)
        return True
    except Exception:
        return False


def migrate_local_to_kv(path):
    """Migrate an existing local token bank to KV if KV is enabled and the KV key is empty.
    Returns True if migration succeeded or was not needed, False on error."""
    if not KV_ENABLED:
        return True  # Nothing to migrate
    try:
        key = os.path.basename(path)
        raw, ver, ts = kv_get(key)
        if raw is not None:
            # KV already has data; no migration needed
            return True
        # KV is empty; check local file
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and len(data) > 0:
                return kv_put(key, data)
        return True  # No local data either; nothing to migrate
    except Exception:
        return False
