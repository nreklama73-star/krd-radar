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


def _check_proxy(proxy_addr: str) -> str | None:
    try:
        proxy_handler = urllib.request.ProxyHandler({
            "http": f"http://{proxy_addr}",
            "https": f"http://{proxy_addr}",
        })
        opener = urllib.request.build_opener(proxy_handler, urllib.request.HTTPSHandler(context=CTX))
        req = urllib.request.Request(
            "https://httpbin.org/ip",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        )
        with opener.open(req, timeout=2.5) as resp:
            if resp.status == 200:
                return proxy_addr
    except Exception:
        return None
    return None


def init_proxies(max_working: int = 5):
    global _WORKING_PROXIES, _INITIALIZED
    if _INITIALIZED:
        return _WORKING_PROXIES
    _INITIALIZED = True
    if RU_PROXY:
        _WORKING_PROXIES.append(RU_PROXY)
        return _WORKING_PROXIES

    candidates = []
    for src in PROXY_SOURCES:
        try:
            req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=4.0, context=CTX) as resp:
                lines = resp.read().decode("utf-8", errors="ignore").splitlines()
                for line in lines:
                    line = line.strip()
                    if ":" in line and line[0].isdigit():
                        candidates.append(line)
        except Exception:
            continue

    if not candidates:
        return []

    random.shuffle(candidates)
    sample = candidates[:40]
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
        for res in ex.map(_check_proxy, sample):
            if res:
                _WORKING_PROXIES.append(res)
                if len(_WORKING_PROXIES) >= max_working:
                    break
    print(f"[Прокси-ротатор] Найдено рабочих прокси: {len(_WORKING_PROXIES)}")
    return _WORKING_PROXIES


def fetch_url_smart(url: str, timeout: float = 8.0, headers: dict | None = None, try_proxy: bool = True) -> str:
    hdrs = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    }
    if headers:
        hdrs.update(headers)

    if RU_PROXY:
        try:
            proxy_handler = urllib.request.ProxyHandler({
                "http": f"http://{RU_PROXY}",
                "https": f"http://{RU_PROXY}",
            })
            opener = urllib.request.build_opener(proxy_handler, urllib.request.HTTPSHandler(context=CTX))
            req = urllib.request.Request(url, headers=hdrs)
            with opener.open(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="ignore")
        except Exception:
            pass

    try:
        req = urllib.request.Request(url, headers=hdrs)
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=CTX))
        with opener.open(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except Exception as direct_err:
        if not try_proxy:
            raise direct_err

    proxies = init_proxies()
    if not proxies:
        raise RuntimeError("Прямой доступ недоступен, рабочие прокси не найдены")

    last_err = None
    for p in random.sample(proxies, min(2, len(proxies))):
        try:
            proxy_handler = urllib.request.ProxyHandler({
                "http": f"http://{p}",
                "https": f"http://{p}",
            })
            opener = urllib.request.build_opener(proxy_handler, urllib.request.HTTPSHandler(context=CTX))
            req = urllib.request.Request(url, headers=hdrs)
            with opener.open(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="ignore")
        except Exception as e:
            last_err = e
            continue
    raise last_err or RuntimeError("Все попытки через прокси завершились таймаутом")


fetch_with_proxy = fetch_url_smart
fetch_url_with_proxy = fetch_url_smart
get_url = fetch_url_smart
