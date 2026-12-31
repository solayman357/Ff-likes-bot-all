import time, json, os, requests, urllib3
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

API_DIR = os.path.dirname(os.path.abspath(__file__))

RISHU = b'4>!?DMF*4U+:T$.4'
YADAV = b'tru1*eN!tIC.b}j~'
AES_KEY = RISHU
AES_IV = YADAV

OAUTH_URL = "https://100067.connect.garena.com/oauth/guest/token/grant"
MAJOR_LOGIN_URL = "https://loginbp.ppmainecoonghj.com/MajorLogin"
INSPECT_URL = "https://100067.connect.garena.com/oauth/token/inspect"

CLIENT_SECRET = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
CLIENT_ID = "100067"

RELEASE_VERSION = "OB56"
PROTOBUF_OFFSET = 64

FIELD_108_HEX = (
    "474752450101010071020000b71a36d81e6c85948ec6d11e28c3c95d2cc7b43d33face8e41"
    "6473efe9adb8801e96e4c9a4f6bb2ade2e535afca479cad8d5eb3847b4bbf6b43dde8389"
    "00f3e34874c12603ffbe82b5c8a542aad4900986c4a9c87c8d5beeedacc3ff8ec5a8ea69"
    "a255ef8b4b960acf83bb15750798d9ea59f601bf0a13e7f2724ce926ad3b5db819978e56"
    "e12b2fa8a0966828fe242c62417e287fbe4501148b064a25e47fcb34566f656a732d3290"
    "80a35ff3cf4428699b4d7deaccd2b65a1291fea201e7f14a97ec298c424e45c6655d39f7"
    "8de51bc0b8e62c771bb604ebcab4223536a87c08d368fe8c9a3fb3f3a6f41724a0935ca0"
    "c9a1205be59444197cc269a7a440aa11978a3b0b7cab25795350e721386938c0d9e63b83"
    "0db73a77be5df80a2c9cb4f2f6efac24d86f4c404df729cf985e09e1d4df7e24fcd5003e"
    "8e79367d8e16630b36a2485fae2d42df8b828b573df4b9ed3a1af671e8de6add92041fa6"
    "7a4f7f1ce2c7a1409f9c0e69183c49c4c722806c9822ffd022d4ac4a9b0dd5708c3250"
    "02a05726f96297e8f1e32cce4a3f8bf7b56cb17d02d1e62b2047ffac74adbb7f5cafb118"
    "108b7538a6561b8f87594f5480c9561e7a594cd8f4cb1b8abaa198ee175c7a28e7658d67"
    "fea0c782a1c281d4c7b5a61511d3f80007bda0e61319ced80a150e99dde76be294751198"
    "cb7e065d4a54ddfbc6783d339689a3fedeb3d7ecda364780ed44e9cba0acd48d85e5210c"
    "b7f4cf44ea585def989d43897481a2271fa4f13296bf2944afd810cce29e0bfba569a299"
    "4991e9d9dd0f3ddc34484a3bff4bcdc8ef58e971eb207836ace8d4ae137717792938206e"
    "a07d3f534583cb4b69dfe30d025ece5bf8afb4797628513800098aff10a4a382ae521c38"
    "84149ae45e1d0b977a7b2676ce31eb627033a8a64fd9469e1b6ccadbd9"
)
FIELD_108 = bytes.fromhex(FIELD_108_HEX)

FIELD_94 = "KqsHT5MBY79p5BkHU7gXnLO87Dnz2DCdyFER7oFJSwOmfsO3zITK/+eGJM47v9GpPcyWg/jWyaRFNaZEYntv66Fc2Z3HCaCUDjfSIjgpB1XCUrdC"


def VarintEncode(Number):
    Result = []
    while True:
        Byte = Number & 0x7F
        Number >>= 7
        if Number:
            Byte |= 0x80
        Result.append(Byte)
        if not Number:
            break
    return bytes(Result)


def EncodeField(FieldNum, Value):
    if isinstance(Value, int):
        Tag = (FieldNum << 3) | 0
        return VarintEncode(Tag) + VarintEncode(Value)
    if isinstance(Value, str):
        ValueBytes = Value.encode('utf-8')
        Tag = (FieldNum << 3) | 2
        return VarintEncode(Tag) + VarintEncode(len(ValueBytes)) + ValueBytes
    if isinstance(Value, bytes):
        Tag = (FieldNum << 3) | 2
        return VarintEncode(Tag) + VarintEncode(len(Value)) + Value
    raise TypeError("Unsupported field type")


def AssembleProto(Data):
    Result = b''
    for FieldNum, Value in Data.items():
        Result += EncodeField(FieldNum, Value)
    return Result


def AesEncrypt(Data):
    Cipher = AES.new(AES_KEY, AES.MODE_CBC, AES_IV)
    return Cipher.encrypt(pad(Data, AES.block_size))


def BuildMajorLoginPayload(AccessToken, OpenId, Region="IND", Platform=4):
    return {
        3: time.strftime("%Y-%m-%d %H:%M:%S"),
        4: "free fire",
        5: 1,
        7: "1.135.3",
        8: "Android OS 13 / API-33 (TP1A.220624.014/00WW_3_39R)",
        9: "Handheld",
        10: "45412",
        11: "WIFI",
        12: 1280,
        13: 720,
        14: "360",
        15: "ARM64 FP ASIMD AES | 2352 | 8",
        16: 5460,
        17: "Mali-G610",
        18: "OpenGL ES 3.2 v1.g18p0-01eac0.b33b817028390e264da1d545106aea44",
        19: "Google|5ac7e8a5-a5d9-4fd7-92d9-4e7a63e49874",
        20: "45.43.32.136",
        21: "en",
        22: OpenId,
        23: str(Platform),
        24: "Handheld",
        25: "Nokia Nokia G10",
        26: Region.upper(),
        29: AccessToken,
        30: 1,
        41: "45412",
        42: "WIFI",
        57: "7428b253defc164018c604a1ebbfebdf",
        60: 28294,
        61: 25314,
        62: 2268,
        64: 25442,
        65: 28294,
        66: 25442,
        67: 28294,
        70: Platform,
        73: 1,
        74: "/data/app/~~-mErar03--5K0DUxMgnYfg==/com.garena.game.ffi-sfX3lzLuop7lL8lN15uj4Q==/lib/arm64",
        76: 3,
        77: "c36f629f511d029e451d306176defc22|/data/app/~~-mErar03--5K0DUxMgnYfg==/com.garena.game.ffi-sfX3lzLuop7lL8lN15uj4Q==/base.apk",
        78: 3,
        79: 2,
        81: "64",
        83: "2019121492",
        85: 3,
        86: "OpenGLES2",
        87: 8191,
        88: 4,
        92: 3394,
        93: "android",
        94: FIELD_94.encode("utf-8"),
        95: 2000000,
        96: '{"cur_rate":[30,45,60],"support_etc2":false}',
        97: 1,
        98: 1,
        99: str(Platform),
        100: str(Platform),
        102: b"",
        104: 33603,
        105: 1,
        106: "https://dl.cdn.freefiremobile.com/live/ABHotUpdates/|https://dl-core.cdn.freefiremobile.com/live/ABHotUpdates/|6a424c8e961f5b2ca2bb70259b5a2685",
        107: "1.4ef81b4991eb0446",
        108: FIELD_108,
    }


def BuildMajorLoginBody(AccessToken, OpenId, Region="IND", Platform=4):
    return AesEncrypt(AssembleProto(BuildMajorLoginPayload(AccessToken, OpenId, Region, Platform)))


def BuildMajorLoginHeaders(Encrypted):
    return {
        "Host": "loginbp.ppmainecoonghj.com",
        "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "Accept": "*/*",
        "Accept-Encoding": "deflate, gzip",
        "X-GA-SV": str(int(time.time())),
        "Authorization": "Bearer",
        "X-GA": "v1 1",
        "ReleaseVersion": RELEASE_VERSION,
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Unity-Version": "2018.4.12f1",
        "Content-Length": str(len(Encrypted)),
    }


def FindJwtInDecoded(Decoded):
    if isinstance(Decoded, dict):
        for Value in Decoded.values():
            Result = FindJwtInDecoded(Value)
            if Result:
                return Result
    elif isinstance(Decoded, bytes):
        if Decoded.startswith(b'eyJ'):
            try:
                return Decoded.decode('utf-8')
            except:
                pass
    elif isinstance(Decoded, list):
        for Item in Decoded:
            Result = FindJwtInDecoded(Item)
            if Result:
                return Result
    return None


def SendMajorLogin(AccessToken, OpenId, Region="IND", Platform=4):
    Encrypted = BuildMajorLoginBody(AccessToken, OpenId, Region, Platform)
    Headers = BuildMajorLoginHeaders(Encrypted)
    try:
        Response = requests.post(MAJOR_LOGIN_URL, data=Encrypted, headers=Headers, timeout=30, verify=False)
        if Response.status_code != 200:
            return None
        if len(Response.content) <= PROTOBUF_OFFSET:
            return None
        ProtoBytes = Response.content[PROTOBUF_OFFSET:]
        try:
            bp = __import__('blackboxprotobuf')
            Decoded, _ = bp.decode_message(ProtoBytes)
            Jwt = FindJwtInDecoded(Decoded)
            if Jwt:
                return Jwt
        except Exception:
            pass
        Text = Response.content.decode('utf-8', errors='ignore')
        Start = Text.find("eyJ")
        if Start != -1:
            End = Start
            while End < len(Text) and Text[End] not in ['"', ' ', '\n', '\r', '\t', '\x00']:
                End += 1
            Jwt = Text[Start:End]
            if Jwt.count('.') >= 2:
                return Jwt
        return None
    except Exception:
        return None


def GetOpenIdFromAccessToken(AccessToken):
    try:
        Response = requests.get(INSPECT_URL, params={"token": AccessToken}, timeout=10, verify=False)
        if Response.status_code == 200:
            return Response.json().get("open_id")
    except Exception:
        pass
    return None


def GetJwtFromAccessToken(AccessToken, OpenId=None):
    if not OpenId:
        OpenId = GetOpenIdFromAccessToken(AccessToken)
        if not OpenId:
            return None
    for Platform in range(1, 10):
        Jwt = SendMajorLogin(AccessToken, OpenId, Platform=Platform)
        if Jwt:
            return Jwt
        time.sleep(0.1)
    return None


def GetJwtFromGuest(Uid, Password):
    OAuthData = {
        'uid': Uid,
        'password': Password,
        'response_type': 'token',
        'client_type': '2',
        'client_secret': CLIENT_SECRET,
        'client_id': CLIENT_ID
    }
    OAuthHeaders = {'User-Agent': 'GarenaMSDK/4.0.19P9(SM-M526B ;Android 13;pt;BR;)'}
    try:
        OAuthResponse = requests.post(OAUTH_URL, data=OAuthData, headers=OAuthHeaders, timeout=10, verify=False)
        if OAuthResponse.status_code != 200:
            return None
        OAuthJson = OAuthResponse.json()
        AccessToken = OAuthJson.get('access_token')
        OpenId = OAuthJson.get('open_id')
        if not AccessToken or not OpenId:
            return None
    except Exception:
        return None
    return GetJwtFromAccessToken(AccessToken, OpenId)


def _detect_region_from_jwt(jwt):
    try:
        import base64
        payload_b64 = jwt.split('.')[1]
        payload_b64 += '=' * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_b64))
        return (payload.get('lock_region') or payload.get('noti_region') or 'BD').upper()
    except Exception:
        return 'BD'


def run_refresh(accounts_file=None, workers=4, log=print):
    """Generate fresh JWTs from guest accounts.

    Clears existing BD/IND token banks first, then writes all newly generated
    tokens into their region-specific files (default BD).
    Returns a dict with counts.
    """
    if accounts_file is None:
        accounts_file = os.path.join(API_DIR, "bot2_accounts_254.json")
    if not os.path.exists(accounts_file):
        log(f"[!] Accounts file not found: {accounts_file}")
        return {"total": 0, "success": 0, "bd": 0, "ind": 0}

    with open(accounts_file, "r", encoding="utf-8") as f:
        accounts = json.load(f)

    total = len(accounts)
    log(f"[+] Loaded {total} accounts from {os.path.basename(accounts_file)}")

    # Cycle start: remove ALL previous tokens
    bd_path = os.path.join(API_DIR, "jwt_token (7).json")
    ind_path = os.path.join(API_DIR, "nwwakktoken_ind.json")
    with open(bd_path, "w", encoding="utf-8") as f:
        json.dump([], f)
    with open(ind_path, "w", encoding="utf-8") as f:
        json.dump([], f)
    log("[+] Cleared previous BD/IND token banks")

    bd_tokens = []
    ind_tokens = []
    success = 0

    from concurrent.futures import ThreadPoolExecutor, as_completed

    def _work(acc):
        uid = acc.get("uid")
        password = acc.get("password")
        if not uid or not password:
            return None
        return GetJwtFromGuest(uid, password)

    done = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_work, acc): acc for acc in accounts}
        for fut in as_completed(futures):
            acc = futures[fut]
            done += 1
            try:
                jwt = fut.result()
            except Exception:
                jwt = None
            if jwt:
                success += 1
                region = _detect_region_from_jwt(jwt)
                if region == "IND":
                    ind_tokens.append({"token": jwt})
                else:
                    bd_tokens.append({"token": jwt})
                log(f"[{done}/{total}] uid={acc.get('uid')} OK region={region}")
            else:
                log(f"[{done}/{total}] uid={acc.get('uid')} FAILED")
            # Persist incrementally so partial progress is kept
            if done % 20 == 0:
                with open(bd_path, "w", encoding="utf-8") as f:
                    json.dump(bd_tokens, f, indent=2)
                with open(ind_path, "w", encoding="utf-8") as f:
                    json.dump(ind_tokens, f, indent=2)

    with open(bd_path, "w", encoding="utf-8") as f:
        json.dump(bd_tokens, f, indent=2)
    with open(ind_path, "w", encoding="utf-8") as f:
        json.dump(ind_tokens, f, indent=2)

    log(f"[+] Done. success={success}/{total} bd={len(bd_tokens)} ind={len(ind_tokens)}")
    return {"total": total, "success": success, "bd": len(bd_tokens), "ind": len(ind_tokens)}


def main():
    run_refresh()


if __name__ == "__main__":
    main()
