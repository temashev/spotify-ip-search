#!/usr/bin/env python3
"""Обновление sources.json: сбор и проверка SNI-прокси для Spotify."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import ssl
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import find_spotify_ip as app  # noqa: E402


VERIFY_DOMAINS = (
    "open.spotify.com",
    "accounts.spotify.com",
    "api.spotify.com",
    "spclient.wg.spotify.com",
    "i.scdn.co",
    "apresolve.spotify.com",
    "audio-fa.scdn.co",
)
BONUS_DOMAINS = (
    "open.spotifycdn.com",
    "dealer.spotify.com",
    "clienttoken.spotify.com",
    "audio-ak-spotify-com.akamaized.net",
)
MAX_PRIORITY_IPS = 6
MAX_PUBLISHED_IPS = 60


def gather_candidates(curl, cfg):
    candidates = []
    seen = set()

    def add(ip):
        valid = app.public_ipv4(ip)
        if valid and valid not in seen:
            seen.add(valid)
            candidates.append(valid)

    for ip in cfg.get("priorityIPs", []):
        add(ip)

    context = ssl.create_default_context()
    with ThreadPoolExecutor(max_workers=16) as pool:
        doh_futures = []
        for group in ("priorityDoH", "wireDoH"):
            for _, ep in cfg.get(group, {}).items():
                for domain in ("open.spotify.com", "spclient.wg.spotify.com"):
                    doh_futures.append(pool.submit(app.wire_doh_lookup, curl, domain, ep, None))

        smart_future = pool.submit(app.smart_dns_lookup, "open.spotify.com", None, context)
        list_futures = [
            pool.submit(app.host_list, curl, label, url, app.listed_hosts_ips)
            for label, url in cfg.get("hostLists", {}).items()
        ]
        disc_futures = [
            pool.submit(app.host_list, curl, label, url, app.discussion_ips)
            for label, url in cfg.get("discussions", {}).items()
        ]

        for fut in doh_futures:
            ips, _ = fut.result()
            for ip in sorted(ips):
                add(ip)

        smart_ips, _ = smart_future.result()
        for ip in sorted(smart_ips):
            add(ip)

        for fut in list_futures + disc_futures:
            _, ips, _ = fut.result()
            for ip in ips:
                add(ip)

    for ip in cfg.get("published", []):
        add(ip)

    return candidates


def verify_candidates(curl, candidates):
    # Сначала параллельно проверяем CORE_DOMAINS на всех кандидатах,
    # затем на ответивших — остальные домены из VERIFY_DOMAINS + BONUS_DOMAINS.
    extra_domains = tuple(d for d in (*VERIFY_DOMAINS, *BONUS_DOMAINS) if d not in app.CORE_DOMAINS)
    with ThreadPoolExecutor(max_workers=24) as pool:
        core_map = {ip: set(app.CORE_DOMAINS) for ip in candidates}
        results = app.check_candidates(pool, curl, core_map, 4, False, None)
        passed_by_ip = {}
        for item in results:
            if item.usable:
                passed_by_ip.setdefault(item.ip, {})[item.domain] = item.seconds

        core_ok_ips = [
            ip for ip, domains_map in passed_by_ip.items()
            if all(d in domains_map for d in app.CORE_DOMAINS)
        ]
        if core_ok_ips:
            extra_map = {ip: set(extra_domains) for ip in core_ok_ips}
            for item in app.check_candidates(pool, curl, extra_map, 4, False, None):
                if item.usable:
                    passed_by_ip.setdefault(item.ip, {})[item.domain] = item.seconds

    verified = []
    for ip in core_ok_ips:
        domains_map = passed_by_ip[ip]
        if all(d in domains_map for d in VERIFY_DOMAINS):
            verified.append({
                "ip": ip,
                "coverage": len(domains_map),
                "elapsed": sum(domains_map.values()),
            })
    verified.sort(key=lambda r: (-r["coverage"], r["elapsed"], r["ip"]))
    return verified


def main():
    sources_path = ROOT / "sources.json"
    cfg = json.loads(sources_path.read_text(encoding="utf-8"))
    app.apply_sources_config(cfg)

    curl = shutil.which("curl.exe") or shutil.which("curl")
    if not curl:
        print("curl not found", file=sys.stderr)
        return 2

    if app.ip_is_overridden(curl):
        print("Tunnel/proxy intercepts HTTPS by SNI (1.1.1.1 check passed); skipping update.", flush=True)
        return 0

    candidates = gather_candidates(curl, cfg)
    print(f"Collected {len(candidates)} candidate IPs", flush=True)

    verified = verify_candidates(curl, candidates)
    print(f"Verified {len(verified)} multi-origin SNI proxy IPs", flush=True)
    for item in verified[:10]:
        print(
            f"  {item['ip']:16} coverage={item['coverage']}/{len(VERIFY_DOMAINS) + len(BONUS_DOMAINS)} "
            f"elapsed={item['elapsed']:.2f}s",
            flush=True,
        )

    if len(verified) < 2:
        print("Too few verified proxies (< 2); keeping existing priorityIPs/published unchanged.", flush=True)
        return 0

    verified_ips = [item["ip"] for item in verified]
    cfg["priorityIPs"] = verified_ips[:MAX_PRIORITY_IPS]

    # Сохраняем подтверждённые рабочие наверху + прежние (на случай гео-ограниченных прокси для РФ).
    merged_published = []
    seen = set()
    for ip in verified_ips + [p for p in cfg.get("published", []) if app.public_ipv4(p)]:
        if ip not in seen:
            seen.add(ip)
            merged_published.append(ip)
    cfg["published"] = merged_published[:MAX_PUBLISHED_IPS]

    sources_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Updated sources.json", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
