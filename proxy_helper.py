import os
import urllib.request
import urllib.error
import ssl
import random
import concurrent.futures

_WORKING_PROXIES = []
_INITIALIZED = False

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

RU_PROXY = (os.environ.get("RU_PROXY") or "").strip()

PROXY_SOURCES = [
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
    "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt",
]


def _build_opener(proxy_addr: str | None = None):
    handlers = [urllib.request.HTTPSHandler(context=CTX)]
    if proxy_addr:
        clean_proxy = proxy_addr.replace("http://", "").replace("https://", "").strip()
        handlers.append(urllib.request.ProxyHandler({
            "http": f"http://{clean_proxy}",
            "https": f"http://{clean_proxy}",
        }))
    return urllib.request.build_opener(*handlers)


def _check_proxy(proxy_addr: str) -> str | None:
    try:
        opener = _build_opener(proxy_addr)
        req = urllib.request.Request(
            "https://httpbin.org/ip",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        )
        with opener.open(req, timeout=3.0) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            if resp.status == 200 and '"origin"' in body:
                return proxy_addr
    except Exception:
        return None
    return None


def init_proxies(max_working: int = 6):
    global _WORKING_PROXIES, _INITIALIZED
    if _INITIALIZED:
        return _WORKING_PROXIES
    _INITIALIZED = True
    if RU_PROXY:
        _WORKING_PROXIES.append(RU_PROXY)
        return _WORKING_PROXIES

    candidates = set()
    for src in PROXY_SOURCES:
        try:
            req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=5.0, context=CTX) as resp:
                lines = resp.read().decode("utf-8", errors="ignore").splitlines()
                for line in lines:
                    line = line.strip()
                    if ":" in line and line[0].isdigit():
                        candidates.add(line)
        except Exception:
            continue

    if not candidates:
        return []

    sample = random.sample(list(candidates), min(60, len(candidates)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=25) as ex:
        for res in ex.map(_check_proxy, sample):
            if res:
                _WORKING_PROXIES.append(res)
                if len(_WORKING_PROXIES) >= max_working:
                    break
    print(f"[Прокси-ротатор] Найдено рабочих HTTPS-прокси: {len(_WORKING_PROXIES)}")
    return _WORKING_PROXIES


def fetch_url_smart(url: str, timeout: float = 10.0, headers: dict | None = None, try_proxy: bool = True) -> str:
    hdrs = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    }
    if headers:
        hdrs.update(headers)

    if RU_PROXY:
        try:
            opener = _build_opener(RU_PROXY)
            req = urllib.request.Request(url, headers=hdrs)
            with opener.open(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="ignore")
        except Exception:
            pass

    try:
        opener = _build_opener(None)
        req = urllib.request.Request(url, headers=hdrs)
        with opener.open(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except Exception as direct_err:
        if not try_proxy:
            raise direct_err

    proxies = init_proxies()
    if not proxies:
        raise RuntimeError("Прямой доступ недоступен, рабочие прокси не найдены")

    last_err = None
    attempts = random.sample(proxies, min(3, len(proxies)))
    for p in attempts:
        try:
            opener = _build_opener(p)
            req = urllib.request.Request(url, headers=hdrs)
            with opener.open(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="ignore")
        except Exception as e:
            last_err = e
            if "SSL" in str(e) or "403" in str(e) or "404" in str(e):
                if p in _WORKING_PROXIES and len(_WORKING_PROXIES) > 1:
                    _WORKING_PROXIES.remove(p)
            continue
    raise last_err or RuntimeError("Все попытки через прокси завершились ошибкой")


fetch_with_proxy = fetch_url_smart
fetch_url_with_proxy = fetch_url_smart
get_url = fetch_url_smart
