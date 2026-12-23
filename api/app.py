# zexxyh4x Free Fire Like API — OB56
# Author: zexxyh4x

from flask import Flask, request, jsonify
import asyncio, os, sys, json, binascii, logging, warnings
import requests, aiohttp
from datetime import datetime

warnings.filterwarnings("ignore")
try:
    import urllib3
    urllib3.disable_warnings()
except Exception:
    pass

from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
from google.protobuf.json_format import MessageToJson
from google.protobuf.message import DecodeError

import like_pb2
import uid_generator_pb2
import visit_count_pb2

RELEASE_VERSION = "OB56"
HOST = "0.0.0.0"
import os
PORT = int(os.environ.get("PORT", 5000))


# ── Bot 1 speed features ──
LIKE_CONCURRENCY = int(os.environ.get("LIKE_CONCURRENCY", "400"))
LIKE_LIMIT_BACKOFF = 0.5
LIKES_PER_TOKEN_PER_DAY = 100
LIKES_PER_USER_REQUEST = 50000
MAX_SEND_SECONDS = 30
LIKE_RETRY_ROUNDS = 1
LIKE_SEND_CHUNK = 10000
LIKE_SEND_CHUNK_DELAY = 0

_TOKEN_USAGE = {}   # token -> likes sent today
_TOKEN_FAILURES = {}   # token -> failure count


class _Fmt(logging.Formatter):
    ICONS = {"DEBUG": "·", "INFO": "›", "WARNING": "!", "ERROR": "×", "CRITICAL": "×"}
    def format(self, r):
        icon = self.ICONS.get(r.levelname, "·")
        msg = r.getMessage()
        if " | " in msg:
            tag, body = msg.split(" | ", 1)
            tag = tag.strip().upper()[:6].ljust(6)
        else:
            tag, body = r.levelname[:6].ljust(6), msg
        line = f"{icon} {self.formatTime(r, '%H:%M:%S')} ┃ {tag} ┃ {body}"
        if r.exc_info:
            line += "\n" + self.formatException(r.exc_info)
        return line


log = logging.getLogger("zexxy")
log.setLevel(logging.INFO)
log.handlers.clear()
_h = logging.StreamHandler(sys.stdout)
_h.setFormatter(_Fmt())
log.addHandler(_h)
log.propagate = False
logging.getLogger("werkzeug").setLevel(logging.ERROR)


app = Flask(__name__)
app.json.sort_keys = False


# ── zexxyh4x VAULT — obfuscated AES key + IV ────────────────────────────────
# Seed "zexxyh4x" → LCG keystream → XOR → plaintext key/IV at import time.
_ZZX_SEED = "zexxyh4x"
_ZZX_KEY_BLOB = bytes.fromhex("014234a3b1f193f681a9be2621187b68")
_ZZX_IV_BLOB  = bytes.fromhex("410e60addfd99bfdc1b5d63217413f22")


def _keystream(seed, n):
    s = sum(ord(c) for c in seed) & 0xFFFFFFFF
    out = bytearray()
    for _ in range(n):
        s = (s * 31 + 17) & 0xFF
        out.append(s)
    return bytes(out)


def _unlock(blob, seed=_ZZX_SEED):
    ks = _keystream(seed, len(blob))
    return bytes(a ^ b for a, b in zip(blob, ks))


_KEY = _unlock(_ZZX_KEY_BLOB)
_IV  = _unlock(_ZZX_IV_BLOB)
assert len(_KEY) == 16 and len(_IV) == 16, "zexxyh4x vault: unlock failed"


def zexxyh4x_encrypt(data):
    c = AES.new(_KEY, AES.MODE_CBC, _IV)
    return binascii.hexlify(c.encrypt(pad(data, AES.block_size))).decode()


aes_encrypt = zexxyh4x_encrypt


def get_client_url(region):
    if region == "IND":
        return "https://clientbp.freefireind.in"
    if region in ("BR", "US", "SAC", "NA"):
        return "https://client.us.freefiremobile.com"
    return "https://clientbp.ppmainecoonghj.com"


def _token_file(region):
    _api_dir = os.path.dirname(os.path.abspath(__file__))
    if region == "IND":
        return os.path.join(_api_dir, "nwwakktoken_ind.json")
    if region in ("BR", "US", "SAC", "NA"):
        return os.path.join(_api_dir, "token_br.json")
    return os.path.join(_api_dir, "newwtoken_bd.json")


def load_tokens(region):
    try:
        if region == "BD":
            with open(_token_file(region), "r", encoding="utf-8") as f:
                return json.load(f)
        with open(_token_file(region), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        log.error(f"TOKENS | region={region} error={e}")
        return None


def build_like_payload(uid, region):
    m = like_pb2.like()
    m.uid = int(uid)
    m.region = region
    return m.SerializeToString()


def build_uid_payload(uid):
    m = uid_generator_pb2.uid_generator()
    m.saturn_ = int(uid)
    m.garena = 1
    return m.SerializeToString()


def enc_uid(uid):
    try:
        return zexxyh4x_encrypt(build_uid_payload(uid))
    except Exception as e:
        log.error(f"ENC   | uid={uid} error={e}")
        return None


def decode_protobuf(data):
    try:
        info = visit_count_pb2.Info()
        info.ParseFromString(data)
        return info
    except Exception as e:
        log.error(f"PROTO | error={e}")
        return None


def _headers(token):
    return {
        'User-Agent': "Dalvik/2.1.0 (Linux; U; Android 9; ASUS_Z01QD Build/PI)",
        'Connection': "Keep-Alive",
        'Accept-Encoding': "gzip",
        'Authorization': f"Bearer {token}",
        'Content-Type': "application/x-www-form-urlencoded",
        'Expect': "100-continue",
        'X-Unity-Version': "2018.4.11f1",
        'X-GA': "v1 1",
        'ReleaseVersion': RELEASE_VERSION,
    }


def fetch_player(enc_uid_hex, region, token):
    url = get_client_url(region) + "/GetPlayerPersonalShow"
    try:
        r = requests.post(
            url,
            data=bytes.fromhex(enc_uid_hex),
            headers=_headers(token),
            verify=False,
            timeout=15,
        )
        return decode_protobuf(r.content)
    except Exception as e:
        log.error(f"FETCH | region={region} error={e}")
        return None


async def send_like(enc_uid_hex, token, url):
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(
                url,
                data=bytes.fromhex(enc_uid_hex),
                headers=_headers(token),
                timeout=aiohttp.ClientTimeout(total=15),
                ssl=False,
            ) as r:
                return r.status
    except Exception as e:
        log.error(f"SEND  | error={e}")
        return None


LIKE_LIMIT_MARKER = b"DAILY_LIKE_PROFILE_LIMIT"
LIKE_SEND_CHUNK = 10000
LIKE_SEND_CHUNK_DELAY = 0
LIKE_RETRY_ROUNDS = 4


async def _send_single_like_with_retries(session, encrypted_like_payload, token_dict, url, attempts=2):
    """Send one like with retries on 400/5xx/network errors (OB55 speed logic)."""
    edata = bytes.fromhex(encrypted_like_payload)
    token_value = token_dict.get("token", "")
    if not token_value:
        return 999
    headers = {
        'User-Agent': "Dalvik/2.1.0 (Linux; U; Android 9; ASUS_Z01QD Build/PI)",
        'Connection': "Keep-Alive",
        'Accept-Encoding': "gzip",
        'Authorization': f"Bearer {token_value}",
        'Content-Type': "application/x-www-form-urlencoded",
        'Expect': "100-continue",
        'X-Unity-Version': "2018.4.11f1",
        'X-GA': "v1 1",
        'ReleaseVersion': RELEASE_VERSION,
    }
    status = 997
    body = b""
    for attempt in range(attempts):
        try:
            async with session.post(url, data=edata, headers=headers,
                                    timeout=aiohttp.ClientTimeout(total=5)) as response:
                status = response.status
                body = await response.read()
        except asyncio.TimeoutError:
            status = 998
        except Exception:
            status = 997

        if status == 200:
            return status

        if 400 <= status < 500:
            if LIKE_LIMIT_MARKER in body or b"LIKE_PROFILE_LIMIT" in body:
                if attempt < attempts - 1:
                    await asyncio.sleep(LIKE_LIMIT_BACKOFF)
                    continue
            return status

        if attempt < attempts - 1:
            await asyncio.sleep(LIKE_LIMIT_BACKOFF)
    return status


async def blast_likes(uid, region, url, total=None, batch=5, delay=0.2):
    payload = build_like_payload(uid, region)
    enc = zexxyh4x_encrypt(payload)

    tokens = load_tokens(region)
    if not tokens:
        return None

    if total is None:
        total = len(tokens)

    selected_tokens = tokens[:total]
    n = len(selected_tokens)

    connector = aiohttp.TCPConnector(limit=LIKE_CONCURRENCY, force_close=False)
    shared = aiohttp.ClientSession(connector=connector,
                                   timeout=aiohttp.ClientTimeout(total=5))
    try:
        pending = list(range(n))
        round_results = {}
        started = datetime.now()

        for round_no in range(LIKE_RETRY_ROUNDS):
            if not pending:
                break
            if (datetime.now() - started).total_seconds() > MAX_SEND_SECONDS:
                break

            results_this_round = {}
            for i in range(0, len(pending), LIKE_SEND_CHUNK):
                idxs = pending[i:i + LIKE_SEND_CHUNK]
                chunk_tasks = [
                    _send_single_like_with_retries(shared, enc, selected_tokens[j], url)
                    for j in idxs
                ]
                chunk_res = await asyncio.gather(*chunk_tasks, return_exceptions=True)
                for j, r in zip(idxs, chunk_res):
                    results_this_round[j] = r

                if i + LIKE_SEND_CHUNK < len(pending):
                    await asyncio.sleep(LIKE_SEND_CHUNK_DELAY)

            still_failed = []
            for j in pending:
                r = results_this_round.get(j)
                round_results[j] = r
                if not (isinstance(r, int) and r == 200):
                    still_failed.append(j)
            pending = still_failed

            if pending and round_no < LIKE_RETRY_ROUNDS - 1:
                await asyncio.sleep(1)

        results = [round_results.get(i) for i in range(n)]
    finally:
        try:
            await shared.close()
        except Exception:
            pass

    dist = {}
    for r in results:
        k = r if isinstance(r, int) else (type(r).__name__ if isinstance(r, Exception) else "None")
        dist[k] = dist.get(k, 0) + 1
    log.info(
        f"BLAST | uid={uid} region={region} shots={total} "
        f"batch=all delay=0s dist={dist}"
    )
    return results


@app.route('/like', methods=['GET'])
def handle_like():
    uid = request.args.get("uid")
    region = request.args.get("region") or request.args.get("server_name", "").upper()
    t0 = datetime.now()

    if not uid or not region:
        log.warning("LIKE  | reject — missing uid/region")
        return jsonify({"error": "uid and region are required"}), 400

    try:
        tokens = load_tokens(region)
        if not tokens:
            if region == "IND":
                return jsonify({
                    "status": 0,
                    "error": "IND like will available soon",
                    "message": "No IND tokens available right now. Please try again later or use BD region.",
                    "uid": uid,
                    "region": region,
                }), 200
            raise Exception("could not load tokens for this region")

        default_limit = len(tokens)
        req_limit = int(request.args.get("limit", default_limit))
    except (TypeError, ValueError):
        req_limit = default_limit
    req_limit = max(10, min(10000, req_limit))

    log.info(f"LIKE  | uid={uid} region={region} limit={req_limit} → start")

    try:
        token_file = _token_file(region)
        token_count = req_limit

        primary = tokens[0]['token']
        enc = enc_uid(uid)
        if not enc:
            raise Exception("failed to encrypt uid")

        base_url = get_client_url(region)
        like_url = base_url + "/LikeProfile"

        before = fetch_player(enc, region, primary)
        if before is None:
            raise Exception("could not fetch player info (check uid / region)")

        bj = json.loads(MessageToJson(before))
        before_likes = int(bj.get('AccountInfo', {}).get('Likes', 0) or 0)

        asyncio.run(blast_likes(uid, region, like_url, total=req_limit))

        after = fetch_player(enc, region, primary)
        if after is None:
            raise Exception("could not fetch player info after likes")

        aj = json.loads(MessageToJson(after))
        acct = aj.get('AccountInfo', {})
        after_likes = int(acct.get('Likes', 0) or 0)
        player_uid = int(acct.get('UID', 0) or 0)
        player_name = str(acct.get('PlayerNickname', ''))
        player_region = str(acct.get('PlayerRegion', region))
        try:
            player_level = int(acct.get('Levels', 0) or 0)
        except Exception:
            player_level = 0

        gained = after_likes - before_likes
        status = 1 if gained != 0 else 2

        ms = int((datetime.now() - t0).total_seconds() * 1000)
        log.info(
            f"LIKE  | uid={uid} region={region} "
            f"file={token_file} tokens={token_count} "
            f"before={before_likes} after={after_likes} gained=+{gained} "
            f"status={status} time={ms}ms"
        )

        return app.response_class(
            response=json.dumps({
                "LikesGivenByAPI": gained,
                "LikesafterCommand": after_likes,
                "LikesbeforeCommand": before_likes,
                "PlayerNickname": player_name,
                "Level": player_level,
                "Region": player_region,
                "UID": player_uid,
                "status": status,
                "version": RELEASE_VERSION,
                "URLusedForLike": base_url,  
                "TokenCount": token_count,
                "Owner": "zexxyh4x",
            }),
            status=200,
            mimetype='application/json',
        )

    except Exception as e:
        ms = int((datetime.now() - t0).total_seconds() * 1000)
        log.error(f"LIKE  | uid={uid} region={region} failed in {ms}ms — {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/', methods=['GET'])
def home():
    here = os.path.dirname(os.path.abspath(__file__))
    f = os.path.join(here, "index.html")

    if os.path.exists(f):
        try:
            with open(f, "r", encoding="utf-8") as fh:
                page = fh.read()
            page = page.replace("{{VERSION}}", RELEASE_VERSION)
            page = page.replace("{{TIME}}", datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            return page, 200, {'Content-Type': 'text/html; charset=utf-8'}
        except Exception as e:
            log.error(f"HOME  | index.html error={e}")

    return jsonify({
        "status": "online",
        "message": "zexxyh4x FF Like API is running",
        "version": RELEASE_VERSION,
        "endpoints": {
            "like": "/like?uid=<uid>&region=<REGION>",
            "status": "/status",
        },
        "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }), 200


@app.route('/apistatus', methods=['GET'])
def apistatus():
    tokens = load_tokens("BD")
    return jsonify({
        "status": "online",
        "version": RELEASE_VERSION,
        "active_tokens": len(tokens) if tokens else 0,
        "total_api_tokens": len(tokens) if tokens else 0,
        "token_file": _token_file("BD"),
        "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }), 200


@app.route('/token_info', methods=['GET'])
def token_info():
    _api_dir = os.path.dirname(os.path.abspath(__file__))

    def _load_json(fname):
        try:
            with open(os.path.join(_api_dir, fname), "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    def _count_lines(fname):
        try:
            with open(os.path.join(_api_dir, fname), "r", encoding="utf-8") as f:
                return sum(1 for line in f if line.strip())
        except Exception:
            return 0

    tokens = _load_json("newwtoken_bd.json") or []
    token_count = len(tokens)
    combined = token_count

    ind_tokens = _load_json("nwwakktoken_ind.json") or []
    ind_token_count = len(ind_tokens)

    total_accounts = _count_lines("account_bd.txt")

    return jsonify({
        "status": "online",
        "version": RELEASE_VERSION,
        "active_tokens": combined,
        "total_api_tokens": combined,
        "tokens": combined,
        "ind_tokens": ind_token_count,
        "used_today": 0,
        "capacity_today": 0,
        "remaining_today": combined,
        "LIKES_PER_TOKEN_PER_DAY": 100,
        "source_account_count": total_accounts,
        "total": {
            "tokens": combined,
            "ind_tokens": ind_token_count,
            "used_today": 0,
            "capacity_today": 0,
            "remaining_today": combined,
            "total_bd_accounts": total_accounts,
            "active_bd_accounts": total_accounts,
            "invalid_bd_accounts": 0,
            "total_ind_accounts": 0,
        },
        "files": {
            "newwtoken_bd.json": {"token_count": token_count},
            "nwwakktoken_ind.json": {"token_count": ind_token_count},
            "account_bd.txt": {"token_count": total_accounts},
        },
        "config": {
            "LIKES_PER_TOKEN_PER_DAY": 100,
        },
        "source": {
            "source_account_count": total_accounts,
            "account_source_file": "account_bd.txt",
        },
        "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }), 200


@app.route('/status', methods=['GET'])
def status():
    return jsonify({
        "status": "online",
        "version": RELEASE_VERSION,
        "api": "zexxyh4x FF Like API",
        "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }), 200


if __name__ == '__main__':
    print(f"zexxyh4x FF Like API | {RELEASE_VERSION} | http://{HOST}:{PORT}")
    print("servers: IND BR US SAC NA BD")
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False)