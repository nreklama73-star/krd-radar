import random
import re
import ssl
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

PROXY_SOURCES = [
    "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=4000&country=RU&ssl=all&anonymity=all",
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
    "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt",
    "https://raw.githubusercontent.com/mmpx12/proxy-list/master/http.txt",
]

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
}

_WORKING_PROXIES = None


def _download_raw_proxies():
    candidates = set()
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    for src in PROXY_SOURCES:
        try:
            req = urllib.request.Request(src, headers=DEFAULT_HEADERS)
            with urllib.request.urlopen(req, timeout=5, context=ctx) as resp:
                text = resp.read().decode("utf-8", errors="ignore")
            for m in re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}:\d{2,5}\b", text):
                candidates.add(m)
        except Exception:
            continue

    items = list(candidates)
    random.shuffle(items)
    return items[:120]


def _check_single_proxy(proxy_addr, test_url="https://ya.ru", timeout=3.5):
    try:
        proxy_handler = urllib.request.ProxyHandler({
            "http": f"http://{proxy_addr}",
            "https": f"http://{proxy_addr}",
        })
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        opener = urllib.request.build_opener(proxy_handler, urllib.request.HTTPSHandler(context=ctx))
        req = urllib.request.Request(test_url, headers=DEFAULT_HEADERS)
        with opener.open(req, timeout=timeout) as resp:
            if resp.status < 400:
                return proxy_addr
    except Exception:
        return None
    return None


def get_working_proxies(max_count=12):
    global _WORKING_PROXIES
    if _WORKING_PROXIES is not None:
        return _WORKING_PROXIES

    raw = _download_raw_proxies()
    if not raw:
        _WORKING_PROXIES = []
        return _WORKING_PROXIES

    alive = []
    with ThreadPoolExecutor(max_workers=25) as pool:
        futures = {pool.submit(_check_single_proxy, p): p for p in raw}
        for fut in as_completed(futures):
            res = fut.result()
            if res:
                alive.append(res)
                if len(alive) >= max_count:
                    break

    _WORKING_PROXIES = alive
    print(f"[Прокси-ротатор] Подобрано живых прокси для РФ/веба: {len(alive)}")
    return alive


def fetch_with_fallback(url, headers=None, timeout=8, use_proxy_first=False):
    hdrs = dict(DEFAULT_HEADERS)
    if headers:
        hdrs.update(headers)

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    def _direct():
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
        req = urllib.request.Request(url, headers=hdrs)
        with opener.open(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="ignore")

    if not use_proxy_first:
        try:
            return _direct()
        except Exception:
            pass

    proxies = get_working_proxies()
    if proxies:
        sample = random.sample(proxies, min(4, len(proxies)))
        for p in sample:
            try:
                proxy_handler = urllib.request.ProxyHandler({
                    "http": f"http://{p}",
                    "https": f"http://{p}",
                })
                opener = urllib.request.build_opener(proxy_handler, urllib.request.HTTPSHandler(context=ctx))
                req = urllib.request.Request(url, headers=hdrs)
                with opener.open(req, timeout=timeout) as resp:
                    if resp.status < 400:
                        return resp.read().decode("utf-8", errors="ignore")
            except Exception:
                continue

    if use_proxy_first:
        return _direct()

    raise TimeoutError(f"Не удалось загрузить {url} ни напрямую, ни через прокси")
