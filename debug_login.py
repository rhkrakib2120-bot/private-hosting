import asyncio, traceback
import httpx
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from protobuf_decoder.protobuf_decoder import Parser
from Pb2 import MajoRLoGinrEs_pb2
from datetime import datetime

UID      = input("UID: ").strip()
PASSWORD = input("Password: ").strip()
REGION   = (input("Region [BD]: ").strip() or "BD").upper()

AES_KEY = b'Yg&tc%DEuh6%Zc^8'
AES_IV  = b'6oyZDr22E3ychjM%'

REGION_STORE_COUNTRY = {"BD":"bd","IND":"in","PK":"pk","SG":"sg","ID":"id","BR":"br","ME":"ae","NA":"us","EU":"de","TH":"th","VN":"vn"}
REGION_LANG = {"BD":"bn","IND":"hi","PK":"ur","SG":"en","ID":"id","BR":"pt","ME":"ar","NA":"en","EU":"en","TH":"th","VN":"vi"}

DEFAULT_HEADERS = {
    'User-Agent': 'UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)',
    'Connection': 'Keep-Alive', 'Accept-Encoding': 'gzip',
    'Content-Type': 'application/x-www-form-urlencoded',
    'Expect': '100-continue', 'X-Unity-Version': '2018.4.12f1',
    'X-GA-SV': '1789535859', 'X-GA': 'v1 1', 'ReleaseVersion': 'OB55'
}

def _pb_varint(n):
    if n < 0: n = (1 << 64) + n
    out = bytearray()
    while True:
        b = n & 0x7F; n >>= 7
        if n: b |= 0x80
        out.append(b)
        if not n: break
    return bytes(out)

def _pb_tag(f, w): return _pb_varint((f << 3) | w)

def _pb_field(f, v):
    if isinstance(v, bool): v = int(v)
    if isinstance(v, int): return _pb_tag(f, 0) + _pb_varint(v)
    if isinstance(v, str):
        d = v.encode('utf-8'); return _pb_tag(f, 2) + _pb_varint(len(d)) + d
    if isinstance(v, (bytes, bytearray)):
        d = bytes(v); return _pb_tag(f, 2) + _pb_varint(len(d)) + d
    return b""

def aes_encrypt(b): return AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(b, AES.block_size))
def aes_decrypt(b):
    try: return unpad(AES.new(AES_KEY, AES.MODE_CBC, AES_IV).decrypt(b), AES.block_size)
    except Exception: return None

async def get_version(http):
    from google_play_scraper import app as play_scraper
    loop = asyncio.get_event_loop()
    country = REGION_STORE_COUNTRY.get(REGION, "bd")
    lang = REGION_LANG.get(REGION, "en")
    v = await loop.run_in_executor(None, lambda: play_scraper('com.dts.freefireth', lang=lang, country=country))
    version = v.get("version", "1.132.21")
    url = (f"https://version.ggwhitehawk.com/live/ver.php?version={version}"
           f"&lang={lang}&device=android&channel=android&appstore=googleplay"
           f"&region={REGION}&whitelist_version=1.3.0&whitelist_sp_version=1.0.0")
    r = await http.get(url)
    data = r.json()
    return data.get("latest_release_version"), data.get("remote_version"), data.get("server_url")

async def get_token(http):
    url = "https://100067.connect.garena.com/oauth/guest/token/grant"
    hdrs = {"Host":"100067.connect.garena.com","User-Agent":"Dalvik/2.1.0 (Linux; U; Android 12; SM-G998B Build/SP1A.210812.016)","Content-Type":"application/x-www-form-urlencoded","Accept-Encoding":"gzip, deflate, br","Connection":"close"}
    data = {"uid":UID,"password":PASSWORD,"response_type":"token","client_type":"2","client_secret":"2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3","client_id":"100067"}
    r = await http.post(url, headers=hdrs, data=data)
    if r.status_code != 200:
        print(f"[-] OAuth HTTP {r.status_code}: {r.text[:200]}")
        return None
    rd = r.json()
    return rd.get("open_id"), rd.get("access_token"), rd.get("platform", 4)

def build_payload(open_id, access_token, platform, client_version):
    now = str(datetime.now())[:-7]
    parts = []
    f = lambda n, v: parts.append(_pb_field(n, v))
    f(3, now); f(4, "free fire")
    f(5, int(platform))
    f(7, str(client_version))
    f(8, "Android OS 12 / API-31 (SP1A.210812.016/G998BXXU3BUK8)")
    f(9, "samsung"); f(10, "JIO"); f(11, "WIFI")
    f(12, 1440); f(13, 3200); f(14, "560")
    f(15, "ARM64 FP ASIMD AES | 1820 | 8"); f(16, 8192)
    f(17, "Mali-G78")
    f(18, "OpenGL ES 3.2 v1.r32p1-01eac0.3466d54a9f5b4e8f5c2e1a3b8d6f4e2c")
    f(19, "Google|11111111-2222-3333-4444-555555555555")
    f(20, "27.59.76.116")
    f(21, REGION_LANG.get(REGION, "en"))
    f(22, str(open_id))
    f(23, str(platform))
    f(24, "Handheld")
    f(25, "SM-G998B"); f(26, REGION)
    f(29, str(access_token)); f(30, 1)
    f(41, "JIO"); f(42, "WIFI")
    f(57, "7428b253defc164018c604a1ebbfebdf")
    f(60, 128000); f(61, 42100); f(62, 854); f(64, 11466)
    f(65, 128000); f(66, 42100); f(67, 128000)
    f(73, 1)
    f(74, "/data/app/~~1111111111111111111111==/com.dts.freefireth-2222222222222222222222==/lib/arm64")
    f(76, 2)
    f(77, "33333333333333333333333333333333|/data/app/~~1111111111111111111111==/com.dts.freefireth-2222222222222222222222==/base.apk")
    f(78, 2); f(79, 2); f(81, "64"); f(83, "2019121229")
    f(85, 3); f(86, "OpenGLES2"); f(87, 8191); f(88, 4)
    f(92, 15078); f(93, "android")
    f(94, "KqsHTx3+QOmBRR1WKvaWewlcpqJBfjki+PPHQoQG8+0yV+Uos7gUFFjHMQ/e7u6han6Fl77r7c3vMN3p8UbKgN+nfycQCgwBmWgBzomx2gj84c+p")
    f(95, 111207)
    base = b"".join(parts)
    extra = b""
    extra += _pb_field(96, '{"cur_rate":[90,60,120],"support_etc2":false}')
    extra += _pb_field(97, 1)
    extra += _pb_field(99, str(platform))
    extra += _pb_field(100, str(platform))
    extra += _pb_field(102, b"\x17]ENWU\x0eR5")
    extra += _pb_field(104, 52882)
    extra += _pb_field(105, 1)
    extra += _pb_field(106, "https://dl.ak.freefiremobile.com/live/ABHotUpdates/|https://core-ak.freefiremobile.com/live/ABHotUpdates/|6b2078db9d22dd98f8e9386a39af8462")
    extra += _pb_field(107, "c8e41b7a93f02d56e1a94c7b8203f5d1")
    return aes_encrypt(base + extra)

async def main():
    print("="*60)
    print(f"[*] UID={UID} REGION={REGION}")
    print("="*60)
    async with httpx.AsyncClient(verify=False, timeout=20.0) as http:
        rv, cv, server_url = await get_version(http)
        print(f"[+] server_url = {server_url}")
        print(f"[+] release={rv} client={cv}")
        tg = await get_token(http)
        if not tg: return
        open_id, access_token, platform = tg
        print(f"[+] open_id={open_id}")
        print(f"[+] platform={platform}")
        payload = build_payload(open_id, access_token, platform, cv)
        print(f"[+] payload len = {len(payload)} bytes")
        url = f"{server_url}MajorLogin" if server_url.endswith('/') else f"{server_url}/MajorLogin"
        headers = DEFAULT_HEADERS.copy()
        headers["ReleaseVersion"] = str(rv)
        print(f"[*] POST {url}")
        r = await http.post(url, headers=headers, data=payload)
        print(f"[+] MajorLogin HTTP {r.status_code}")
        raw = r.content
        print(f"[+] RAW TEXT: {raw[:300]}")
        if r.status_code == 200:
            for label, buf in [("raw", raw), ("raw[64:]", raw[64:]), ("aes(raw)", aes_decrypt(raw) or b""), ("aes(raw[64:])", aes_decrypt(raw[64:]) if len(raw)>64 else b"")]:
                if not buf: continue
                try:
                    m = MajoRLoGinrEs_pb2.MajorLoginRes()
                    m.ParseFromString(buf)
                    if m.account_uid:
                        print(f"[✓] {label}: uid={m.account_uid} token={m.token[:20] if m.token else ''}... url={m.url}")
                        return
                except Exception: pass
                for off in range(min(64, len(buf))):
                    try:
                        m = MajoRLoGinrEs_pb2.MajorLoginRes()
                        m.ParseFromString(buf[off:])
                        if m.account_uid and m.token:
                            print(f"[✓] {label} @offset {off}: uid={m.account_uid} token={m.token[:20]}... url={m.url}")
                            return
                    except Exception: pass
        print("\n── protobuf field dump ──")
        try:
            p = Parser().parse(raw.hex())
            for r_ in p:
                print(f"  field {r_.field} wire {r_.wire_type} data {str(r_.data)[:60]}")
        except Exception as e:
            print(f"parser fail: {e}")

asyncio.run(main())
