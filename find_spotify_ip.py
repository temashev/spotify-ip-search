#!/usr/bin/env python3
"""Поиск IPv4 для Spotify (веб-плеер, десктоп и аудиопотоки). Python 3.9+ и curl."""

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import ctypes
from dataclasses import dataclass
from html import unescape
from ipaddress import IPv4Address
import json
import os
if os.name == "nt":
    from ctypes import wintypes
from pathlib import Path
import re
import shutil
import socket
import ssl
import struct
import subprocess
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import urljoin, urlsplit


VERSION = "2.1.0"
LATEST_RELEASE_API = "https://api.github.com/repos/temashev/spotify-ip-search/releases/latest"
LATEST_RELEASE_URL = "https://github.com/temashev/spotify-ip-search/releases/latest"
SOURCES_REMOTE_URL = "https://raw.githubusercontent.com/temashev/spotify-ip-search/main/sources.json"
METADATA_PATH = "/metadata/4/track/3n3Ppam7vgaVa1iaRUc9Lp"
SPEED_TEST_TARGETS = (
    ("https://open.spotify.com/", 50_000),
    ("https://i.scdn.co/image/ab67616d0000b273ff9ca10b55ce82ae553c8228", 10_000),
)
MIN_SPEED_KBPS = 30.0

TARGETS = {
    # Базовые домены (веб-плеер, вход, API)
    "spotify.com": "/",
    "www.spotify.com": "/",
    "api.spotify.com": "/v1/me",
    "login5.spotify.com": "/",
    "encore.scdn.co": "/",
    "gew1-spclient.spotify.com": METADATA_PATH,
    "spclient.wg.spotify.com": METADATA_PATH,
    "api-partner.spotify.com": "/pathfinder/v1/query",
    "aet.spotify.com": "/",
    "accounts.spotify.com": "/login",
    "open.spotify.com": "/",
    "accounts.scdn.co": "/",
    "gew1-dealer.spotify.com": "/",
    "www-growth.scdn.co": "/",
    "scdn.co": "/",
    "www.scdn.co": "/",
    "i.scdn.co": "/image/ab67616d00001e02ff9ca10b55ce82ae553c8228",
    # Расширенные домены (десктоп-клиент, кластеры, WebSocket и аудио-CDN)
    "apresolve.spotify.com": "/",
    "clienttoken.spotify.com": "/",
    "dealer.spotify.com": "/",
    "gew4-spclient.spotify.com": METADATA_PATH,
    "guc3-spclient.spotify.com": METADATA_PATH,
    "gue1-spclient.spotify.com": METADATA_PATH,
    "gew4-dealer.spotify.com": "/",
    "guc3-dealer.spotify.com": "/",
    "gue1-dealer.spotify.com": "/",
    "open.spotifycdn.com": "/",
    "audio-fa.scdn.co": "/",
    "audio4-fa.scdn.co": "/",
    "heads-fa.scdn.co": "/",
    "audio-ak-spotify-com.akamaized.net": "/",
}

CORE_DOMAINS = (
    "open.spotify.com",
    "accounts.spotify.com",
    "api.spotify.com",
    "spclient.wg.spotify.com",
)
AUDIO_DESKTOP_DOMAINS = (
    "apresolve.spotify.com",
    "audio-fa.scdn.co",
)
DISCOVERY_DOMAINS = (*CORE_DOMAINS, "i.scdn.co")

CDN_ROOTS = {
    "encore.scdn.co",
    "accounts.scdn.co",
    "www-growth.scdn.co",
    "scdn.co",
    "www.scdn.co",
    "open.spotifycdn.com",
    "audio-fa.scdn.co",
    "audio4-fa.scdn.co",
    "heads-fa.scdn.co",
}
SPCLIENT_DOMAINS = {
    "spclient.wg.spotify.com",
    "gew1-spclient.spotify.com",
    "gew4-spclient.spotify.com",
    "guc3-spclient.spotify.com",
    "gue1-spclient.spotify.com",
    "api-partner.spotify.com",
}
DEALER_DOMAINS = {
    "dealer.spotify.com",
    "gew1-dealer.spotify.com",
    "gew4-dealer.spotify.com",
    "guc3-dealer.spotify.com",
    "gue1-dealer.spotify.com",
}
EMPTY_404_DOMAINS = {
    "login5.spotify.com",
    "aet.spotify.com",
    "clienttoken.spotify.com",
}

SYSTEM_DNS = "Системный DNS"
LOCAL = "Локальное разрешение"
SMART_DNS = "SmartDNS dns.malw.link"
SMART_DNS_SERVERS = ("179.254.166.171", "164.5.224.81")

DOH_RESOLVERS = {
    "Google Public DNS": ("https://dns.google/resolve", "8.8.8.8"),
    "Cloudflare DNS": ("https://cloudflare-dns.com/dns-query", "1.1.1.1"),
}

PRIORITY_DOH = {
    "Zapret.moe DNS": ("https://dns.zapret.moe/dns-query", ""),
    "Bezmezhau Sync": ("https://sync.bezmezhau.com/dns-query", ""),
    "Dagami DNS": ("https://dns.dagami.ru/dns-query", ""),
}

WIRE_DOH = {
    "Bezmezhau DNS": ("https://dns.bezmezhau.com/dns-query", ""),
    "Wlrus DNS": ("https://dns.wlrus.cfd/dns-query", ""),
    "Common Network DNS": ("https://dns.commonnet.work/dns-query", ""),
    "Tamaev DNS": ("https://tamaev-gifts.xyz/dns-query", ""),
    "dns.malw.link Gateway": ("https://5u35p8m9i7.cloudflare-gateway.com/dns-query", ""),
}

GEOHIDE_HOSTS = "https://raw.githubusercontent.com/Internet-Helper/GeoHideDNS/main/hosts/"
ZAPRET_HOSTS = "https://raw.githubusercontent.com/StressOzz/Zapret-Manager/main/files/"
HOST_LISTS = {
    "GeoHide EU": GEOHIDE_HOSTS + "eu/hosts",
    "GeoHide RU": GEOHIDE_HOSTS + "hosts",
    "GeoHide US": GEOHIDE_HOSTS + "us/hosts",
    "dns.malw.link hosts": "https://raw.githubusercontent.com/ImMALWARE/dns.malw.link/master/hosts",
    "V3nilla hosts": "https://raw.githubusercontent.com/V3nilla/IPSets-For-Bypass-in-Russia/main/%D0%A0%D0%B0%D0%B7%D0%B1%D0%BB%D0%BE%D0%BA%D0%B8%D1%80%D0%BE%D0%B2%D0%BA%D0%B0%20%D0%BC%D0%BD%D0%BE%D0%B6%D0%B5%D1%81%D1%82%D0%B2%D0%B0%20%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BE%D0%B2(%D0%BF%D1%80%D0%B8%D0%BC%D0%B5%D1%80%20-%20ChatGPT)/hosts",
    "Zapret-Manager EU": ZAPRET_HOSTS + "GeoHide_hosts_EU",
    "Zapret-Manager RU": ZAPRET_HOSTS + "GeoHide_hosts_RU",
    "Zapret-Manager US": ZAPRET_HOSTS + "GeoHide_hosts_US",
    "Zapret-Manager Malw": ZAPRET_HOSTS + "hosts_malw.link.txt",
    "Mafioznik hosts": ZAPRET_HOSTS + "hosts_mafioznik.txt",
}

DISCUSSION_BASE = "https://github.com/Flowseal/zapret-discord-youtube/discussions/"
DISCUSSIONS = {
    "GitHub #5552": DISCUSSION_BASE + "5552",
    "GitHub #12444": DISCUSSION_BASE + "12444",
    "GitHub #4401": DISCUSSION_BASE + "4401",
    "GitHub #10892": DISCUSSION_BASE + "10892",
    "GitHub #15510": DISCUSSION_BASE + "15510",
    "GitHub issue #817": "https://github.com/Flowseal/zapret-discord-youtube/issues/817",
    "V3nilla #63": "https://github.com/V3nilla/IPSets-For-Bypass-in-Russia/issues/63",
}

PRIORITY_IPS = (
    "45.198.0.84",
    "147.45.157.50",
    "185.236.10.57",
    "91.218.247.249",
    "161.104.89.59",
    "217.60.179.6",
)

PUBLISHED_CANDIDATES = (
    "147.45.157.50", "191.217.212.117", "185.236.10.57", "91.218.247.249",
    "46.183.16.225", "143.20.64.55", "143.20.64.192", "217.60.245.219",
    "217.60.245.233", "191.217.212.16", "2.26.80.94", "201.58.191.60",
    "179.254.166.174", "217.144.190.216", "48.102.233.174", "217.60.179.6",
    "31.58.216.201", "37.221.93.128", "37.221.93.141", "5.175.161.3",
    "5.175.161.40", "45.13.237.213", "31.25.239.132", "193.233.112.67",
    "159.194.200.33", "193.233.112.68", "193.233.112.88", "192.255.159.240",
    "192.255.159.241", "107.175.76.134", "192.3.233.253", "2.27.118.34",
    "103.27.157.38", "45.155.204.190", "37.230.192.51", "77.239.114.0",
    "95.182.120.241", "204.12.192.222", "134.0.118.88", "185.246.223.127",
    "185.87.51.182", "142.54.189.109", "63.141.252.206", "46.8.158.6",
    "2.21.72.200", "23.44.131.154", "23.44.136.84", "45.95.233.23",
    "45.144.176.208", "84.21.189.133", "89.169.39.185", "144.31.14.104",
    "193.23.209.189", "204.12.192.221",
)

RESERVE_DNS = {
    "spotify.com": ("35.186.224.24",),
    "www.spotify.com": ("151.101.3.42", "151.101.67.42", "151.101.131.42", "151.101.195.42"),
    "api.spotify.com": ("35.186.224.24",),
    "login5.spotify.com": ("35.186.224.24",),
    "encore.scdn.co": (
        "2.16.168.46", "2.16.168.49", "2.20.245.166", "2.20.245.168",
        "2.20.245.170", "2.20.245.172", "2.20.245.175", "2.20.245.180",
        "2.20.245.182", "184.51.252.188", "184.51.252.192",
    ),
    "gew1-spclient.spotify.com": ("35.186.224.26",),
    "spclient.wg.spotify.com": ("35.186.224.24",),
    "api-partner.spotify.com": ("35.186.224.24",),
    "aet.spotify.com": ("35.186.224.24",),
    "accounts.spotify.com": ("151.101.3.42", "151.101.67.42", "151.101.131.42", "151.101.195.42"),
    "open.spotify.com": ("151.101.3.42", "151.101.67.42", "151.101.131.42", "151.101.195.42"),
    "accounts.scdn.co": ("199.232.210.248", "199.232.214.248"),
    "gew1-dealer.spotify.com": ("35.186.224.33",),
    "www-growth.scdn.co": (
        "2.16.168.36", "2.16.168.39", "2.16.168.41", "2.16.168.44",
        "2.16.168.49", "2.16.168.51", "2.20.245.184", "2.20.245.185",
        "2.20.245.188", "184.51.252.189", "184.51.252.192", "184.51.252.195",
        "184.51.252.200", "184.51.252.209",
    ),
    "www.scdn.co": ("199.232.210.248", "199.232.214.248"),
    "i.scdn.co": (
        "2.16.168.36", "2.16.168.39", "2.16.168.41", "2.16.168.44",
        "2.16.168.49", "2.16.168.51", "2.16.168.54", "2.20.245.185",
        "2.20.245.188", "184.51.252.188", "184.51.252.192",
    ),
}

ZAPRET_HOSTS = (
    "spotify.com",
    "scdn.co",
    "spotifycdn.com",
    "pscdn.co",
    "audio-ak-spotify-com.akamaized.net",
    "audio4-ak-spotify-com.akamaized.net",
    "heads-ak-spotify-com.akamaized.net",
    "heads4-ak-spotify-com.akamaized.net",
)
ZAPRET_LIST_URLS = (
    "https://raw.githubusercontent.com/Flowseal/zapret-discord-youtube/main/lists/list-general.txt",
)

MAX_SOURCE_IPS = 64
WORKERS = 16
MIN_APPLY_DOMAINS = 9
MIN_QUICK_DOMAINS = 18
DNS_FLUSH_FAILED = 3
METADATA_MARKER = b"\n__SPOTIFY_IP_RESULT__\n"


def setup_console():
    if os.name == "nt":
        try:
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
            ctypes.windll.kernel32.SetConsoleCP(65001)
        except Exception:
            pass
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def public_ipv4(value):
    try:
        cleaned = value.strip() if isinstance(value, str) else value
        address = IPv4Address(cleaned)
    except (ValueError, AttributeError):
        return None
    if address.is_global and not address.is_multicast:
        return str(address)
    return None


def app_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _valid_ip_list(values):
    if not isinstance(values, list):
        return None
    result = []
    for value in values:
        if isinstance(value, str) and (ip := public_ipv4(value)):
            result.append(ip)
    return tuple(dict.fromkeys(result))


def _valid_endpoint_map(mapping):
    if not isinstance(mapping, dict):
        return None
    cleaned = {}
    for name, pair in mapping.items():
        if not isinstance(name, str) or not isinstance(pair, (list, tuple)) or len(pair) != 2:
            continue
        url, ip_value = pair[0], pair[1]
        if not isinstance(url, str) or not url.startswith("https://"):
            continue
        pinned = public_ipv4(ip_value) if isinstance(ip_value, str) and ip_value.strip() else ""
        if isinstance(ip_value, str) and ip_value.strip() and not pinned:
            continue
        cleaned[name] = (url, pinned)
    return cleaned or None


def _valid_url_map(mapping):
    if not isinstance(mapping, dict):
        return None
    cleaned = {
        name: url
        for name, url in mapping.items()
        if isinstance(name, str) and isinstance(url, str) and url.startswith("https://")
    }
    return cleaned or None


def _valid_host_list(values):
    if not isinstance(values, list):
        return None
    cleaned = []
    for value in values:
        if not isinstance(value, str):
            continue
        item = value.strip()
        if not item or item.startswith("#") or any(ch.isspace() for ch in item):
            continue
        host = item.lstrip("^").rstrip(".")
        if re.fullmatch(r"[A-Za-z0-9.-]+", host) and "." in host:
            cleaned.append(item)
    return tuple(dict.fromkeys(cleaned))


def _valid_url_list(values):
    if not isinstance(values, list):
        return None
    cleaned = [u.strip() for u in values if isinstance(u, str) and u.strip().startswith("https://")]
    return tuple(dict.fromkeys(cleaned))


def apply_sources_config(data):
    global SMART_DNS_SERVERS, PRIORITY_IPS, PUBLISHED_CANDIDATES
    global DOH_RESOLVERS, PRIORITY_DOH, WIRE_DOH, HOST_LISTS, DISCUSSIONS, RESERVE_DNS
    global ZAPRET_HOSTS, ZAPRET_LIST_URLS

    if not isinstance(data, dict):
        return False

    applied = False
    for key, attr in (
        ("smartDNS", "SMART_DNS_SERVERS"),
        ("priorityIPs", "PRIORITY_IPS"),
        ("published", "PUBLISHED_CANDIDATES"),
    ):
        if key in data and (parsed := _valid_ip_list(data[key])) is not None:
            globals()[attr] = parsed
            applied = True

    for key, attr in (
        ("doh", "DOH_RESOLVERS"),
        ("priorityDoH", "PRIORITY_DOH"),
        ("wireDoH", "WIRE_DOH"),
    ):
        if key in data and (parsed := _valid_endpoint_map(data[key])) is not None:
            globals()[attr] = parsed
            applied = True

    for key, attr in (("hostLists", "HOST_LISTS"), ("discussions", "DISCUSSIONS")):
        if key in data and (parsed := _valid_url_map(data[key])) is not None:
            globals()[attr] = parsed
            applied = True

    if "zapretHosts" in data and (parsed := _valid_host_list(data["zapretHosts"])) is not None:
        ZAPRET_HOSTS = parsed
        applied = True

    if "zapretListURLs" in data and (parsed := _valid_url_list(data["zapretListURLs"])) is not None:
        ZAPRET_LIST_URLS = parsed
        applied = True

    if isinstance(data.get("reserveDNS"), dict):
        reserve = {}
        for domain, ips in data["reserveDNS"].items():
            if isinstance(domain, str) and (parsed := _valid_ip_list(ips)):
                reserve[domain.strip().lower()] = parsed
        if reserve:
            RESERVE_DNS = reserve
            applied = True

    return applied


def load_sources_config(curl, *, use_remote=True, verbose=False):
    source_label = "встроенная"
    local_path = app_dir() / "sources.json"
    if local_path.is_file():
        try:
            local_data = json.loads(local_path.read_text(encoding="utf-8-sig"))
            if apply_sources_config(local_data):
                source_label = "локальный sources.json"
        except (OSError, ValueError):
            pass

    if use_remote:
        error, body = curl_request(curl, SOURCES_REMOTE_URL, 3, limit=512_000, allow_proxy=False)
        if error in (7, 28, 35, 56):
            error, body = curl_request(curl, SOURCES_REMOTE_URL, 3, limit=512_000, allow_proxy=True)
        if not error and body:
            try:
                remote_data = json.loads(body.decode("utf-8-sig"))
                if apply_sources_config(remote_data):
                    source_label = "удалённый sources.json (GitHub)"
            except (ValueError, UnicodeDecodeError):
                pass

    if verbose:
        print(f"Источники · конфигурация: {source_label}", flush=True)
    return source_label


def curl_speed_probe(curl, url, ip, timeout, interface=None):
    args = [
        curl, "-q", "--silent", "--show-error",
        "--ipv4", "--proto", "=https",
        "--noproxy", "*",
        "--connect-timeout", str(min(timeout, 4)),
        "--max-time", str(max(timeout, 6)),
        "--resolve", f"{urlsplit(url).hostname}:443:{ip}",
        "--output", os.devnull,
        "--write-out", "%{http_code}\n%{size_download}\n%{time_total}",
    ]
    if os.name == "nt":
        args.append("--ssl-no-revoke")
    if interface:
        args += ["--interface", interface]
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        response = subprocess.run(
            args + [url],
            capture_output=True,
            timeout=max(timeout, 6) + 3,
            creationflags=creationflags,
        )
    except subprocess.TimeoutExpired:
        return 28, 0, 0, 0.0
    if response.returncode != 0:
        return response.returncode, 0, 0, 0.0
    try:
        code_text, size_text, time_text = response.stdout.decode("utf-8", errors="replace").strip().splitlines()[:3]
        return 0, int(code_text), int(float(size_text)), float(time_text)
    except (ValueError, IndexError):
        return 1, 0, 0, 0.0


def curl_request(curl, url, timeout, *, ip=None, metadata=False, interface=None,
                 limit=4_000_000, accept=None, allow_proxy=False):
    args = [
        curl, "-q", "--silent", "--show-error",
        "--ipv4", "--proto", "=https",
        "--connect-timeout", str(min(timeout, 4)),
        "--max-time", str(timeout),
        "--max-filesize", str(limit),
    ]
    if os.name == "nt":
        # Отключаем проверку отзыва сертификатов Schannel (иначе зависает/падает при блокировке CRL/OCSP).
        args.append("--ssl-no-revoke")
    if not allow_proxy:
        args += ["--noproxy", "*"]
    if ip:
        args += ["--resolve", f"{urlsplit(url).hostname}:443:{ip}"]
    if interface:
        args += ["--interface", interface]
    if accept:
        args += ["--header", f"Accept: {accept}"]
    if metadata:
        args += [
            "--write-out",
            METADATA_MARKER.decode()
            + "%{http_code}\n%{redirect_url}\n%{time_starttransfer}\n%{remote_ip}\n"
            + "%{content_type}\n%header{www-authenticate}",
        ]
    else:
        args += ["--fail"]
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        response = subprocess.run(
            args + [url],
            capture_output=True,
            timeout=timeout + 3,
            creationflags=creationflags,
        )
    except subprocess.TimeoutExpired:
        return 28, b""
    return response.returncode, response.stdout


def skip_dns_name(message, offset):
    while message[offset]:
        length = message[offset]
        if length & 0xC0 == 0xC0:
            return offset + 2
        if length > 63:
            raise ValueError("invalid DNS label")
        offset += 1 + length
    return offset + 1


def build_dns_query(domain, query_id=0x5350):
    question = b"".join(bytes((len(label),)) + label.encode("ascii") for label in domain.split("."))
    return struct.pack("!6H", query_id, 0x0100, 1, 0, 0, 0) + question + b"\x00\x00\x01\x00\x01"


def parse_dns_reply(reply, expected_id=0x5350):
    response_id, flags, questions, answers, _, _ = struct.unpack_from("!6H", reply)
    if (expected_id is not None and response_id != expected_id) or not (flags & 0x8000) or (flags & 0x020F) or questions != 1:
        return set()
    offset = skip_dns_name(reply, 12) + 4
    records = set()
    for _ in range(answers):
        offset = skip_dns_name(reply, offset)
        kind, record_class, _, length = struct.unpack_from("!HHIH", reply, offset)
        offset += 10
        data = reply[offset:offset + length]
        if kind == 1 and record_class == 1 and len(data) == length == 4:
            address = public_ipv4(IPv4Address(data))
            if address:
                records.add(address)
        offset += length
    return records


def smart_dns_lookup(domain, interface, context):
    query = build_dns_query(domain, 0x5350)
    source_address = (interface, 0) if interface else None
    for server in SMART_DNS_SERVERS:
        try:
            with socket.create_connection((server, 853), timeout=3, source_address=source_address) as raw:
                with context.wrap_socket(raw, server_hostname="dns.malw.link") as tls:
                    tls.sendall(struct.pack("!H", len(query)) + query)
                    with tls.makefile("rb") as stream:
                        size_raw = stream.read(2)
                        if len(size_raw) >= 2:
                            size, = struct.unpack("!H", size_raw)
                            reply = stream.read(size)
                            records = parse_dns_reply(reply, 0x5350)
                            if records:
                                return records, ""
        except (OSError, struct.error, IndexError, ValueError):
            pass
        # Фолбэк на UDP/53, если DoT/853 заблокирован или недоступен.
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                udp.settimeout(3)
                if source_address:
                    udp.bind(source_address)
                udp.sendto(query, (server, 53))
                reply, _ = udp.recvfrom(4096)
                records = parse_dns_reply(reply, 0x5350)
                if records:
                    return records, ""
        except (OSError, struct.error, IndexError, ValueError):
            continue
    return set(), "нет ответа SmartDNS"


def doh_lookup(curl, domain, endpoint_info, interface):
    endpoint, ip = endpoint_info
    error, body = curl_request(
        curl, f"{endpoint}?name={domain}&type=A", 4,
        ip=ip or None, interface=interface, limit=64_000,
        accept="application/dns-json",
    )
    if error:
        return set(), f"curl {error}"
    try:
        reply = json.loads(body)
        if reply["Status"] != 0:
            return set(), f"DNS status {reply['Status']}"
        addresses = {
            ip_addr for record in reply.get("Answer", [])
            if record["type"] == 1 and (ip_addr := public_ipv4(record["data"]))
        }
    except (ValueError, KeyError, TypeError):
        return set(), "неожиданный ответ DNS"
    return addresses, ""


def wire_doh_lookup(curl, domain, endpoint_info, interface):
    endpoint, ip = endpoint_info
    query = build_dns_query(domain, 0)
    encoded = base64.urlsafe_b64encode(query).decode("ascii").rstrip("=")
    separator = "&" if "?" in endpoint else "?"
    error, body = curl_request(
        curl, f"{endpoint}{separator}dns={encoded}", 4,
        ip=ip or None, interface=interface, limit=64_000,
        accept="application/dns-message",
    )
    if error:
        return set(), f"curl {error}"
    try:
        addresses = parse_dns_reply(body, expected_id=None)
    except (struct.error, IndexError, ValueError):
        return set(), "неожиданный ответ wire DoH"
    return addresses, ""


def lookup(powershell, curl, domain, source, source_kind, endpoint_info, interface, context):
    if source_kind == "smart":
        return smart_dns_lookup(domain, interface, context)
    if source_kind == "doh":
        return doh_lookup(curl, domain, endpoint_info, interface)
    if source_kind == "wire_doh":
        return wire_doh_lookup(curl, domain, endpoint_info, interface)
    if source == LOCAL:
        try:
            records = socket.getaddrinfo(domain, 443, socket.AF_INET, socket.SOCK_STREAM)
        except OSError as exc:
            return set(), str(exc)
        addresses = [record[4][0] for record in records]
    else:
        command = (
            f"Resolve-DnsName -Name '{domain}' -Type A -DnsOnly -NoHostsFile "
            "-QuickTimeout -ErrorAction Stop | Select-Object -ExpandProperty IPAddress -ErrorAction SilentlyContinue"
        )
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            result = subprocess.run(
                [powershell, "-NoProfile", "-NonInteractive", "-Command", command],
                capture_output=True, timeout=7, creationflags=creationflags,
            )
        except subprocess.TimeoutExpired:
            return set(), "тайм-аут DNS"
        if result.returncode:
            return set(), "ошибка DNS"
        addresses = result.stdout.decode("ascii", errors="replace").split()
    return {ip for value in addresses if (ip := public_ipv4(value))}, ""


def discussion_ips(page):
    page = re.sub(r"<(script|style)\b[^>]*>.*?</\1\s*>", " ", page, flags=re.I | re.S)
    page = unescape(re.sub(r"<[^>]+>", " ", page))
    pattern = (
        r"(?<![\w.])((?:\d{1,3}\.){3}\d{1,3})\s+"
        r"(?:[a-z0-9-]+\.)*(?:spotify\.com|spotifycdn\.(?:com|net)|scdn\.co)\b(?!\.)"
    )
    matches = reversed(re.findall(pattern, page, flags=re.I))
    return list(dict.fromkeys(ip for value in matches if (ip := public_ipv4(value))))[:MAX_SOURCE_IPS]


def listed_hosts_ips(page):
    addresses = {}
    for line in page.splitlines():
        fields = line.partition("#")[0].split()
        if len(fields) < 2:
            continue
        ip = public_ipv4(fields[0])
        domains = {name.rstrip(".").lower() for name in fields[1:]} & TARGETS.keys()
        if ip and domains:
            addresses.setdefault(ip, set()).update(domains)
    return sorted(addresses, key=lambda ip: -len(addresses[ip]))[:MAX_SOURCE_IPS]


@dataclass(frozen=True)
class Probe:
    domain: str
    ip: str
    usable: bool
    reason: str
    seconds: float = 0.0


@dataclass(frozen=True)
class SpeedResult:
    ip: str
    ok: bool
    kbps: float
    seconds: float
    bytes_downloaded: int


def measure_ip_speed(curl, ip, timeout, interface=None):
    total_bytes = 0
    total_seconds = 0.0
    for url, min_size in SPEED_TEST_TARGETS:
        err, code, size, elapsed = curl_speed_probe(curl, url, ip, timeout, interface)
        if err or code != 200 or size < min_size or elapsed <= 0:
            return SpeedResult(ip, False, 0.0, total_seconds + elapsed, total_bytes + size)
        total_bytes += size
        total_seconds += elapsed
    kbps = (total_bytes / 1024.0) / total_seconds if total_seconds > 0 else 0.0
    return SpeedResult(ip, True, kbps, total_seconds, total_bytes)


def expected_spotify_response(domain, code, content_type, authenticate, body, redirect=""):
    if domain == "api.spotify.com":
        if code != 401:
            return False
        try:
            error = json.loads(body)["error"]
            return error["status"] == 401 and "access token" in error["message"].lower()
        except (ValueError, KeyError, TypeError, AttributeError):
            return False

    if domain == "apresolve.spotify.com":
        if code != 200:
            return False
        try:
            payload = json.loads(body)
            return isinstance(payload.get("ap_list"), list) and len(payload["ap_list"]) > 0
        except (ValueError, KeyError, TypeError, AttributeError):
            return False

    if domain in SPCLIENT_DOMAINS:
        return code == 401 and 'realm="spotify"' in authenticate.lower()

    if domain == "i.scdn.co":
        return code == 200 and content_type.lower().startswith("image/") and bool(body)

    if domain in EMPTY_404_DOMAINS:
        return code == 404 and not body.strip()

    if domain in DEALER_DOMAINS:
        return code == 401 and body.strip() == b"401 Unauthorized"

    body_lower = body.lower()
    if domain in CDN_ROOTS:
        return (code == 200 and bool(body_lower)) or (
            code == 403 and (b"access denied" in body_lower or b"forbidden" in body_lower or b"403" in body_lower)
        )

    if domain == "audio-ak-spotify-com.akamaized.net":
        return (
            (code == 200 and bool(body_lower))
            or (code == 403 and (b"access denied" in body_lower or b"forbidden" in body_lower))
            or (code == 400 and (b"invalid url" in body_lower or b"edgesuite.net" in body_lower or b"akamai" in body_lower))
        )

    if domain in ("spotify.com", "www.spotify.com") and code in (301, 302, 303, 307, 308):
        expected = "www.spotify.com" if domain == "spotify.com" else "open.spotify.com"
        destination = urlsplit(redirect)
        return destination.scheme == "https" and destination.netloc.lower() == expected

    return code == 200 and b"<html" in body_lower and b"spotify" in body_lower


def probe(curl, domain, ip, timeout, interface=None, *, retry_timeout=False):
    url = f"https://{domain}{TARGETS[domain]}"
    seconds = 0.0
    for _ in range(4):
        error, data = curl_request(curl, url, timeout, ip=ip, metadata=True, interface=interface)
        if error == 28 and retry_timeout:
            retry_timeout = False
            error, data = curl_request(curl, url, timeout, ip=ip, metadata=True, interface=interface)
        if error:
            return Probe(domain, ip, False, f"curl {error}")
        body, _, metadata = data.rpartition(METADATA_MARKER)
        try:
            code_text, redirect, elapsed, remote_ip, content_type, auth = (
                metadata.decode("utf-8", errors="replace").split("\n", 5)
            )
            code = int(code_text)
            seconds += float(elapsed)
            if remote_ip and remote_ip != ip:
                return Probe(domain, ip, False, "соединение ушло на другой IP")
            if code in (301, 302, 303, 307, 308) and redirect:
                if "why-not-available" in redirect.lower():
                    return Probe(domain, ip, False, "GeoIP блок (недоступно в РФ)")
                next_url = urljoin(url, redirect)
                destination = urlsplit(next_url)
                if destination.scheme == "https" and destination.netloc.lower() == domain:
                    url = next_url
                    continue
            usable = expected_spotify_response(domain, code, content_type, auth, body, redirect)
        except ValueError:
            return Probe(domain, ip, False, "неожиданный ответ")
        return Probe(domain, ip, usable, f"HTTP {code}", seconds)
    return Probe(domain, ip, False, "слишком много перенаправлений")


def physical_addresses(powershell):
    command = (
        "Get-NetAdapter -Physical | Where-Object Status -eq Up | "
        "Get-NetIPConfiguration | Where-Object IPv4DefaultGateway | "
        "ForEach-Object { $_.IPv4Address.IPAddress }"
    )
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        result = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, timeout=7, creationflags=creationflags,
        )
    except subprocess.TimeoutExpired:
        return []
    return result.stdout.decode("ascii", errors="replace").split()


def ip_is_overridden(curl, interface=None):
    return probe(curl, "open.spotify.com", "1.1.1.1", 3, interface).usable


def check_candidates(pool, curl, candidates, timeout, verbose, interface):
    futures = [
        pool.submit(probe, curl, domain, ip, timeout, interface, retry_timeout=True)
        for ip, domains in candidates.items() for domain in TARGETS if domain in domains
    ]
    results = [future.result() for future in futures]
    if verbose:
        for item in results:
            status = "OK" if item.usable else "FAIL"
            print(f"  {status:4} {item.ip:15} {item.domain:34} {item.reason}")
    return results


def scan_candidates(pool, curl, candidates, results, timeout, verbose, interface):
    tested = {(item.ip, item.domain) for item in results}
    core_pairs = {
        ip: {domain for domain in CORE_DOMAINS if domain in domains and (ip, domain) not in tested}
        for ip, domains in candidates.items()
    }
    results.extend(check_candidates(pool, curl, core_pairs, timeout, verbose, interface))
    responsive_ips = {item.ip for item in results if item.usable and item.domain in CORE_DOMAINS}
    remaining = {
        ip: {domain for domain in TARGETS if domain not in CORE_DOMAINS and (ip, domain) not in tested}
        for ip in candidates if ip in responsive_ips
    }
    if any(remaining.values()):
        if verbose:
            print("  Проверяю остальные домены на ответивших IP…", flush=True)
        results.extend(check_candidates(pool, curl, remaining, timeout, verbose, interface))


def ip_score(domains_map, speed=None):
    has_all_core = all(d in domains_map for d in CORE_DOMAINS)
    has_audio_desktop = all(d in domains_map for d in AUDIO_DESKTOP_DOMAINS)
    speed_ok = speed is None or (speed.ok and speed.kbps >= MIN_SPEED_KBPS)
    speed_rank = -round(speed.kbps, 1) if (speed and speed.ok) else 0.0
    return (
        0 if has_all_core else 1,
        0 if has_audio_desktop else 1,
        0 if speed_ok else 1,
        -len(domains_map),
        speed_rank,
        sum(domains_map.values()),
    )


def best_ip(results, speed_map=None):
    passed = {}
    for result in results:
        if result.usable:
            passed.setdefault(result.ip, {})[result.domain] = result.seconds
    ip = min(
        passed,
        key=lambda addr: (*ip_score(passed[addr], speed_map.get(addr) if speed_map else None), addr),
        default=None,
    )
    return ip, len(passed[ip]) if ip else 0


def select_finalists(results, limit=3):
    passed = {}
    for result in results:
        if result.usable:
            passed.setdefault(result.ip, {})[result.domain] = result.seconds
    qualified = [
        ip for ip, domains_map in passed.items()
        if all(d in domains_map for d in CORE_DOMAINS)
    ]
    if not qualified:
        return []
    max_cov = max(len(passed[ip]) for ip in qualified)
    near_best = [ip for ip in qualified if len(passed[ip]) >= max_cov - 1]
    near_best.sort(key=lambda addr: (*ip_score(passed[addr]), addr))
    return near_best[:limit]


def evaluate_finalists_speed(curl, results, timeout, interface=None, verbose=False, speed_map=None):
    if speed_map is None:
        speed_map = {}
    finalists = [ip for ip in select_finalists(results) if ip not in speed_map]
    if not finalists:
        return speed_map
    if verbose or len(finalists) > 1:
        print(f"Скорость  · замер загрузки на лучших IP ({len(finalists)})…", flush=True)
    for ip in finalists:
        res = measure_ip_speed(curl, ip, timeout, interface)
        speed_map[ip] = res
        if verbose:
            if res.ok:
                print(f"  {ip:15} {res.kbps:6.0f} КБ/с ({res.bytes_downloaded // 1024} КБ за {res.seconds:.2f} с)")
            else:
                print(f"  {ip:15} ошибка теста скорости")
    return speed_map


def can_finish_early(results, ip):
    if not ip:
        return False
    passed = {item.domain for item in results if item.ip == ip and item.usable}
    return (
        all(d in passed for d in CORE_DOMAINS)
        and all(d in passed for d in AUDIO_DESKTOP_DOMAINS)
        and len(passed) >= MIN_QUICK_DOMAINS
    )


def confirm_winner(pool, curl, results, timeout, verbose, interface, *, speed_map=None, measure_speed=True):
    candidates = {(item.domain, item.ip): item for item in results}
    confirmed = set()
    while True:
        if measure_speed and any(can_finish_early(candidates.values(), ip) for ip in select_finalists(candidates.values())):
            evaluate_finalists_speed(curl, candidates.values(), timeout, interface, verbose, speed_map)
        best, coverage = best_ip(candidates.values(), speed_map)
        if not best or best in confirmed or not can_finish_early(candidates.values(), best):
            return list(candidates.values())
        print(f"Контрольная проверка {best} на {len(TARGETS)} доменах…", flush=True)
        checks = [pool.submit(probe, curl, domain, best, timeout, interface) for domain in TARGETS]
        failures = []
        for future in checks:
            result = future.result()
            prev = candidates.get((result.domain, result.ip))
            if prev and prev.usable and not result.usable:
                failures.append(result)
            candidates[(result.domain, result.ip)] = result
        if not failures and can_finish_early(candidates.values(), best):
            return list(candidates.values())
        confirmed.add(best)
        if verbose:
            for result in failures:
                print(f"  Нестабильно: {result.ip} {result.domain} ({result.reason})")


def update_hosts_contents(original, ip, domains):
    if b"\x00" in original:
        raise ValueError("Файл hosts содержит нулевые байты. Проверьте его кодировку.")
    bom = b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b""
    content = original[len(bom):]
    newline = b"\r\n" if b"\r\n" in content or b"\n" not in content else b"\n"
    # Удаляем все старые записи любых управляемых нами доменов Spotify, чтобы не оставлять хвостов.
    names = {domain.encode("ascii") for domain in TARGETS}
    lines = []
    for line in content.splitlines(keepends=True):
        body = line.rstrip(b"\r\n")
        fields, separator, comment = body.partition(b"#")
        columns = fields.split()
        aliases = columns[1:]
        kept = [alias for alias in aliases if alias.lower().rstrip(b".") not in names]
        if len(kept) == len(aliases):
            lines.append(line)
        elif kept:
            suffix = b" " + separator + comment if separator else b""
            lines.append(b" ".join([columns[0], *kept]) + suffix + newline)
        elif separator:
            lines.append(separator + comment + newline)
    content = b"".join(lines)
    if content and not content.endswith(b"\n"):
        content += newline
    if ip and domains:
        records = (f"{ip} {domain}".encode("ascii") + newline for domain in domains)
        return bom + content + b"".join(records)
    return bom + content


def write_hosts(path, ip, domains):
    original = path.read_bytes()
    updated = update_hosts_contents(original, ip, domains)
    if updated == original:
        return
    stream = NamedTemporaryFile(dir=path.parent, prefix="hosts.", suffix=".tmp", delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        if path.read_bytes() != original:
            raise OSError("Файл hosts изменился во время записи. Запустите программу ещё раз.")
        replace = ctypes.WinDLL("kernel32", use_last_error=True).ReplaceFileW
        replace.argtypes = [ctypes.c_wchar_p] * 3 + [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
        if not replace(str(path), str(temporary), None, 0, None, None):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        temporary.unlink(missing_ok=True)


def write_system_hosts(ip, domains):
    system = Path(os.environ["SystemRoot"]) / "System32"
    write_hosts(system / "drivers" / "etc" / "hosts", ip, domains)
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        result = subprocess.run(
            [str(system / "ipconfig.exe"), "/flushdns"],
            capture_output=True, timeout=15, creationflags=creationflags,
        )
        dns_ok = result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        dns_ok = False
    return 0 if dns_ok else DNS_FLUSH_FAILED


if os.name == "nt":
    class SHELLEXECUTEINFOW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("fMask", wintypes.ULONG),
            ("hwnd", wintypes.HWND),
            ("lpVerb", wintypes.LPCWSTR),
            ("lpFile", wintypes.LPCWSTR),
            ("lpParameters", wintypes.LPCWSTR),
            ("lpDirectory", wintypes.LPCWSTR),
            ("nShow", ctypes.c_int),
            ("hInstApp", wintypes.HINSTANCE),
            ("lpIDList", ctypes.c_void_p),
            ("lpClass", wintypes.LPCWSTR),
            ("hkeyClass", wintypes.HKEY),
            ("dwHotKey", wintypes.DWORD),
            ("hIcon", wintypes.HANDLE),
            ("hProcess", wintypes.HANDLE),
        ]


def is_admin():
    return os.name == "nt" and bool(ctypes.windll.shell32.IsUserAnAdmin())


def elevated_write(ip, domains, *, restore=False):
    if is_admin():
        return write_system_hosts(ip, domains)

    if getattr(sys, "frozen", False):
        executable = sys.executable
        base_args = []
    else:
        executable = sys.executable
        base_args = [str(Path(__file__).resolve())]

    if restore:
        child_args = [*base_args, "--write-hosts-restore"]
    else:
        child_args = [*base_args, "--write-hosts", ip, ",".join(domains)]

    params = subprocess.list2cmdline(child_args)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ole32 = ctypes.WinDLL("ole32")
    ole32.CoInitializeEx(None, 0x6)
    try:
        hwnd = kernel32.GetConsoleWindow()
        info = SHELLEXECUTEINFOW()
        info.cbSize = ctypes.sizeof(SHELLEXECUTEINFOW)
        info.fMask = 0x40 | 0x100  # SEE_MASK_NOCLOSEPROCESS | SEE_MASK_NO_CONSOLE
        info.hwnd = hwnd
        info.lpVerb = "runas"
        info.lpFile = executable
        info.lpParameters = params
        info.nShow = 0  # SW_HIDE
        if not shell32.ShellExecuteExW(ctypes.byref(info)):
            err = ctypes.get_last_error()
            if err == 1223:  # ERROR_CANCELLED
                raise PermissionError("Запрос прав администратора отменён пользователем")
            raise ctypes.WinError(err)
        if not info.hProcess:
            raise OSError("Windows не вернула процесс записи hosts")
        try:
            kernel32.WaitForSingleObject(info.hProcess, 0xFFFFFFFF)
            exit_code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(exit_code)):
                raise ctypes.WinError(ctypes.get_last_error())
            return exit_code.value
        finally:
            kernel32.CloseHandle(info.hProcess)
    finally:
        ole32.CoUninitialize()


def write_hosts_child(args, *, restore=False):
    if not is_admin():
        return 2
    if restore:
        try:
            return write_system_hosts("", [])
        except (OSError, ValueError) as exc:
            print(exc, file=sys.stderr)
            return 2
    if len(args) != 2:
        return 2
    ip = public_ipv4(args[0])
    domains = [d.strip() for d in args[1].split(",") if d.strip()]
    if not ip or len(domains) < MIN_APPLY_DOMAINS or len(domains) > len(TARGETS):
        return 2
    seen = set()
    for domain in domains:
        if domain not in TARGETS or domain in seen:
            return 2
        seen.add(domain)
    try:
        return write_system_hosts(ip, domains)
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2


def clear_spotify_web_cache():
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    roaming = Path(os.environ.get("APPDATA", ""))
    roots = []
    if local.is_absolute():
        roots.append(local / "Spotify")
        packages = local / "Packages"
        if packages.is_dir():
            roots.extend(package / "LocalCache" / "Spotify" for package in packages.glob("SpotifyAB.SpotifyMusic_*"))
    if roaming.is_absolute():
        roots.append(roaming / "Spotify")

    removed = 0
    failed = False
    for root in roots:
        browser = root / "Browser"
        profiles = [browser, browser / "Default", root / "Default", root / "User Data" / "Default"]
        if browser.is_dir():
            profiles.extend(browser.glob("Profile *"))
        for profile in profiles:
            for name in ("Cache", "Code Cache", "GPUCache"):
                path = profile / name
                try:
                    if path.is_dir() and path.resolve() == path.absolute():
                        shutil.rmtree(path)
                        removed += 1
                except OSError as exc:
                    print(f"Ошибка очистки {path}: {exc}")
                    failed = True
    print(f"Веб-кэш   · очищено папок: {removed}")
    if failed:
        print("Закройте Spotify и повторите запуск, чтобы удалить занятые файлы.")
    return not failed


def apply_result(ip, domains):
    print("\nhosts     · обновляю записи…", flush=True)
    try:
        code = elevated_write(ip, domains, restore=False)
    except PermissionError as exc:
        print(f"hosts     · {exc}")
        return 2
    except (OSError, ValueError) as exc:
        print(f"hosts     · ошибка записи: {exc}")
        return 2

    if code not in (0, DNS_FLUSH_FAILED):
        print(f"hosts     · ошибка записи (код {code})")
        return 2

    print(f"hosts     · записано доменов: {len(domains)}")
    cache_ok = clear_spotify_web_cache()
    print("DNS       · кэш сброшен" if code == 0 else "DNS       · ошибка сброса кэша")
    print("\nПерезапустите Spotify, если он открыт.")
    return 0 if cache_ok and code == 0 else 2


def user_config_path():
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    if local.is_absolute():
        return local / "SpotifyIpSearch" / "config.json"
    return app_dir() / "spotify_ip_search_config.json"


def load_user_config():
    path = user_config_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_user_config(data):
    path = user_config_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def resolve_zapret_paths(candidate):
    if not candidate:
        return None
    try:
        path = Path(candidate).expanduser()
        if not path.exists():
            return None
        path = path.resolve()
    except OSError:
        return None
    if path.is_file():
        if path.suffix.lower() != ".txt":
            return None
        root = path.parent.parent if path.parent.name.lower() == "lists" else path.parent
        return root, path
    for sub in (path / "lists" / "list-general.txt", path / "list-general.txt"):
        if sub.is_file():
            return path, sub
    return None


def _extract_zapret_paths_from_cmd(cmdline):
    if not cmdline:
        return None
    for match in re.finditer(r'--hostlist=(?:"([^"]+)"|([^\s]+))', cmdline, flags=re.I):
        target = match.group(1) or match.group(2)
        if target and "list-general" in target.lower():
            if resolved := resolve_zapret_paths(target):
                return resolved
    for match in re.finditer(r'(?:"([^"]*winws\.exe)"|([A-Za-z]:\\[^\s"]*winws\.exe))', cmdline, flags=re.I):
        exe_path = match.group(1) or match.group(2)
        if exe_path:
            exe = Path(exe_path)
            for root in (exe.parent.parent, exe.parent):
                if resolved := resolve_zapret_paths(root):
                    return resolved
    return None


def _run_ps(powershell, command, timeout=7):
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        res = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, timeout=timeout, creationflags=creationflags,
        )
        return res.stdout.decode("utf-8", errors="replace").strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def query_zapret_wmi(powershell, *, include_processes=False):
    svc_cmd = (
        "Get-CimInstance Win32_Service | Where-Object { $_.PathName -match 'winws|zapret' } | "
        "ForEach-Object { $_.PathName }"
    )
    for line in _run_ps(powershell, svc_cmd).splitlines():
        if resolved := _extract_zapret_paths_from_cmd(line):
            return resolved
    if include_processes:
        proc_cmd = (
            "Get-CimInstance Win32_Process -Filter \"Name='winws.exe'\" | "
            "ForEach-Object { \"$($_.ExecutablePath) $($_.CommandLine)\" }"
        )
        for line in _run_ps(powershell, proc_cmd).splitlines():
            if resolved := _extract_zapret_paths_from_cmd(line):
                return resolved
    return None


def is_winws_running(powershell):
    out = _run_ps(powershell, "if (Get-Process -Name winws -ErrorAction SilentlyContinue) { '1' }")
    return out == "1"


def scan_common_zapret_dirs():
    candidates = []
    home = Path.home()
    roots = [
        app_dir(),
        app_dir().parent,
        Path.cwd(),
        home / "Desktop",
        home / "Downloads",
        home / "Documents",
        home,
    ]
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        drive = Path(f"{letter}:\\")
        if drive.is_dir():
            roots.append(drive)

    seen = set()
    for base in roots:
        if not base.is_dir():
            continue
        if resolved := resolve_zapret_paths(base):
            return resolved
        try:
            for entry in base.iterdir():
                if not entry.is_dir() or entry in seen:
                    continue
                seen.add(entry)
                if "zapret" in entry.name.lower():
                    if resolved := resolve_zapret_paths(entry):
                        return resolved
                    try:
                        for sub in entry.iterdir():
                            if sub.is_dir():
                                if resolved := resolve_zapret_paths(sub):
                                    return resolved
                    except OSError:
                        pass
        except OSError:
            continue
    return None


def pick_zapret_folder(powershell):
    ps_cmd = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
        "$d.Description = 'Выберите папку с zapret (где есть lists\\list-general.txt)'; "
        "if ($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { $d.SelectedPath }"
    )
    selected = _run_ps(powershell, ps_cmd, timeout=120)
    if selected:
        if resolved := resolve_zapret_paths(selected):
            return resolved
    if sys.stdin and sys.stdin.isatty():
        try:
            manual = input("Введите путь к папке zapret (или Enter для отмены): ").strip().strip('"')
        except (EOFError, KeyboardInterrupt):
            return None
        if manual:
            return resolve_zapret_paths(manual)
    return None


def find_zapret_list(powershell, explicit_dir=None, *, prompt_if_missing=False):
    if explicit_dir:
        resolved = resolve_zapret_paths(explicit_dir)
        if resolved:
            cfg = load_user_config()
            cfg["zapret_dir"] = str(resolved[0])
            save_user_config(cfg)
        return resolved

    cfg = load_user_config()
    if saved := cfg.get("zapret_dir"):
        if resolved := resolve_zapret_paths(saved):
            return resolved

    if resolved := query_zapret_wmi(powershell, include_processes=is_admin()):
        cfg["zapret_dir"] = str(resolved[0])
        save_user_config(cfg)
        return resolved

    if resolved := scan_common_zapret_dirs():
        cfg["zapret_dir"] = str(resolved[0])
        save_user_config(cfg)
        return resolved

    if prompt_if_missing:
        if resolved := pick_zapret_folder(powershell):
            cfg["zapret_dir"] = str(resolved[0])
            save_user_config(cfg)
            return resolved
    return None


def fetch_zapret_hosts(curl):
    hosts = list(ZAPRET_HOSTS)
    for url in ZAPRET_LIST_URLS:
        error, body = curl_request(curl, url, 8, limit=2_000_000, allow_proxy=False)
        if error in (7, 28, 35, 56):
            error, body = curl_request(curl, url, 8, limit=2_000_000, allow_proxy=True)
        if error or not body:
            continue
        for raw_line in body.decode("utf-8-sig", errors="replace").splitlines():
            item = raw_line.strip()
            if not item or item.startswith("#") or any(ch.isspace() for ch in item):
                continue
            host = item.lstrip("^").rstrip(".")
            if re.fullmatch(r"[A-Za-z0-9.-]+", host) and "." in host:
                hosts.append(item)
    return list(dict.fromkeys(hosts))


def merge_list_general_contents(original, hosts_to_add):
    if b"\x00" in original:
        raise ValueError("Файл list-general.txt содержит нулевые байты.")
    bom = b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b""
    content = original[len(bom):].decode("utf-8", errors="replace")
    newline = "\r\n" if "\r\n" in content or "\n" not in content else "\n"

    existing = set()
    for line in content.splitlines():
        item = line.partition("#")[0].strip()
        if item:
            existing.add(item.lstrip("^").rstrip(".").lower())

    added = []
    for host in hosts_to_add:
        key = host.lstrip("^").rstrip(".").lower()
        if key not in existing:
            existing.add(key)
            added.append(host)

    if not added:
        return original, []

    if content and not content.endswith("\n"):
        content += newline
    updated = content + "".join(f"{host}{newline}" for host in added)
    return bom + updated.encode("utf-8"), added


def update_zapret_list(curl, powershell, explicit_dir=None, *, prompt_if_missing=False, verbose=False):
    resolved = find_zapret_list(powershell, explicit_dir, prompt_if_missing=prompt_if_missing)
    if not resolved:
        if explicit_dir:
            print(f"Zapret    · не найден list-general.txt в {explicit_dir}")
            return 2
        if prompt_if_missing:
            print("Zapret    · папка с zapret не найдена.")
            return 1
        if verbose:
            print("Zapret    · папка с zapret не обнаружена (пропуск)")
        return 0

    zapret_dir, list_path = resolved
    hosts_to_add = fetch_zapret_hosts(curl)
    original = list_path.read_bytes()
    updated, added = merge_list_general_contents(original, hosts_to_add)
    if not added:
        print(f"Zapret    · {list_path.name} актуален ({zapret_dir})")
        return 0

    backup = list_path.with_suffix(".txt.bak")
    try:
        if not backup.exists():
            backup.write_bytes(original)
        list_path.write_bytes(updated)
    except PermissionError:
        print(f"Zapret    · нет прав на запись в {list_path}. Запустите от имени администратора.")
        return 2
    except OSError as exc:
        print(f"Zapret    · ошибка записи {list_path}: {exc}")
        return 2

    print(f"Zapret    · {list_path}: добавлено хостов: {len(added)}")
    if verbose:
        print("  Добавлены: " + ", ".join(added))
    if is_winws_running(powershell):
        print("Zapret    · перезапустите zapret (winws.exe), чтобы применить обновлённый список.")
    return 0


def show_current_hosts():
    system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    hosts_path = system / "drivers" / "etc" / "hosts"
    try:
        content = hosts_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"hosts     · ошибка чтения: {exc}")
        return 2
    found = []
    for line in content.splitlines():
        fields = line.partition("#")[0].split()
        if len(fields) >= 2 and any(alias.rstrip(".").lower() in TARGETS for alias in fields[1:]):
            found.append(line.strip())
    if not found:
        print("hosts     · записей Spotify не найдено.")
        return 0
    print(f"hosts     · найдено записей Spotify: {len(found)}\n")
    for line in found:
        print(" ", line)
    return 0


def clear_cache_and_dns():
    cache_ok = clear_spotify_web_cache()
    system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        result = subprocess.run(
            [str(system / "ipconfig.exe"), "/flushdns"],
            capture_output=True, timeout=15, creationflags=creationflags,
        )
        dns_ok = result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        dns_ok = False
    print("DNS       · кэш сброшен" if dns_ok else "DNS       · ошибка сброса кэша")
    return 0 if cache_ok and dns_ok else 2


def restore_hosts():
    print("hosts     · удаляю записи Spotify…", flush=True)
    try:
        code = elevated_write("", [], restore=True)
    except PermissionError as exc:
        print(f"hosts     · {exc}")
        return 2
    except (OSError, ValueError) as exc:
        print(f"hosts     · ошибка очистки: {exc}")
        return 2
    if code not in (0, DNS_FLUSH_FAILED):
        print(f"hosts     · ошибка очистки (код {code})")
        return 2
    print("hosts     · записи Spotify удалены")
    print("DNS       · кэш сброшен" if code == 0 else "DNS       · ошибка сброса кэша")
    return 0 if code == 0 else 2


def print_results(results, sources, apply=False, verbose=False, speed_map=None):
    best, coverage = best_ip(results, speed_map)
    count = len({item.ip for item in results})
    print(f"\nРезультат · проверено IP: {count}")
    if best is None:
        print("Подходящий IP не найден.")
        return 1
    print(f"Лучший IP · {best} · {coverage}/{len(TARGETS)} доменов")
    passed = {item.domain for item in results if item.ip == best and item.usable}

    audio_ok = all(d in passed for d in AUDIO_DESKTOP_DOMAINS)
    print(f"Аудио/ПК  · {'подтверждено (аудио CDN + apresolve)' if audio_ok else 'не все домены аудио/ПК доступны'}")

    if speed_map and (speed := speed_map.get(best)):
        if speed.ok:
            print(f"Скорость  · ~{speed.kbps:.0f} КБ/с ({speed.bytes_downloaded // 1024} КБ за {speed.seconds:.2f} с)")
        else:
            print("Скорость  · тест загрузки не пройден")

    essential = [domain for domain in ("open.spotify.com", "accounts.spotify.com") if domain not in passed]
    if essential:
        print(f"Доступ не подтверждён: {', '.join(essential)}")

    if verbose:
        print(f"Источники : {', '.join(sources.get(best, ('неизвестно',)))}")
        omitted = [domain for domain in TARGETS if domain not in passed]
        if omitted:
            print(f"Без ответа: {', '.join(omitted)}")
        print("Проверен HTTPS. Вход в аккаунт проверяется при запуске клиента.")

    ordered_passed = [domain for domain in TARGETS if domain in passed]
    if apply and coverage >= MIN_APPLY_DOMAINS:
        return apply_result(best, ordered_passed)
    if apply:
        print(f"hosts     · запись пропущена, нужны хотя бы {MIN_APPLY_DOMAINS}/{len(TARGETS)} доменов")

    print("\nСтроки для hosts\n")
    for domain in ordered_passed:
        print(f"{best} {domain}")
    return 0 if all(d in passed for d in (*CORE_DOMAINS, *AUDIO_DESKTOP_DOMAINS)) else 1


def host_list(curl, label, url, parse):
    error, body = curl_request(curl, url, 10, limit=8_000_000, allow_proxy=False)
    if error in (7, 28, 35, 56):
        # Если GitHub недоступен напрямую (блокировка/DPI), пробуем через системный прокси.
        error, body = curl_request(curl, url, 10, limit=8_000_000, allow_proxy=True)
    if error:
        return label, [], f"curl {error}"
    return label, parse(body.decode("utf-8-sig", errors="replace")), ""


def check_for_update(curl):
    error, body = curl_request(
        curl, LATEST_RELEASE_API, 3, limit=256_000,
        accept="application/vnd.github+json", allow_proxy=False,
    )
    if error in (7, 28, 35, 56):
        error, body = curl_request(
            curl, LATEST_RELEASE_API, 3, limit=256_000,
            accept="application/vnd.github+json", allow_proxy=True,
        )
    if error:
        return
    try:
        tag = json.loads(body)["tag_name"]
        match = re.fullmatch(r"v?(\d{1,9}\.\d{1,9}\.\d{1,9})", tag)
    except (ValueError, KeyError, TypeError):
        return
    if match is None:
        return
    latest = match.group(1)
    if tuple(map(int, latest.split("."))) > tuple(map(int, VERSION.split("."))):
        print(f"\nДоступно обновление v{latest} · {LATEST_RELEASE_URL}")


def finish_search(curl, results, sources, apply, verbose, *, timeout=5, interface=None, speed_map=None, measure_speed=True):
    if measure_speed:
        if speed_map is None:
            speed_map = {}
        evaluate_finalists_speed(curl, results, timeout, interface, verbose, speed_map)
    status = print_results(results, sources, apply, verbose, speed_map=speed_map)
    check_for_update(curl)
    return status


def pause_at_exit():
    if os.name != "nt":
        return
    try:
        if not sys.stdin or not sys.stdin.isatty():
            return
    except Exception:
        return
    try:
        input("\nНажмите Enter, чтобы закрыть окно…")
    except (EOFError, KeyboardInterrupt):
        pass


def run_search_workflow(curl, powershell, *, should_apply, dns_only=False, excluded=None,
                        selected_ip=None, ignore_tunnel=False, no_remote_config=False,
                        no_speed_test=False, verbose=False, timeout=5,
                        update_zapret=False, no_zapret=False, zapret_dir=None):
    excluded = excluded or set()
    mode = "поиск и обновление hosts" if should_apply else "проверка"
    print(f"Spotify IP Search v{VERSION} · {mode}\n", flush=True)

    load_sources_config(
        curl,
        use_remote=not no_remote_config and not dns_only,
        verbose=verbose,
    )

    interface = None
    if not ignore_tunnel and ip_is_overridden(curl):
        if verbose:
            print("Туннель перенаправляет HTTPS. Ищу физический адаптер…", flush=True)
        interface = next(
            (address for address in physical_addresses(powershell) if not ip_is_overridden(curl, address)),
            None,
        )
        if not interface:
            print("Проверить конкретные IP не удалось. Отключите режим TUN или используйте --ignore-tunnel.")
            return 2
        print("Маршрут   · прямое подключение", flush=True)

    speed_map = {}
    measure_speed = not no_speed_test

    if selected_ip:
        print(f"Проверка  · {selected_ip} на {len(TARGETS)} доменах…", flush=True)
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            results = check_candidates(pool, curl, {selected_ip: TARGETS}, timeout, verbose, interface)
            results = confirm_winner(
                pool, curl, results, timeout, verbose, interface,
                speed_map=speed_map, measure_speed=measure_speed,
            )
        code = finish_search(
            curl, results, {selected_ip: ("IP указан вручную",)}, should_apply, verbose,
            timeout=timeout, interface=interface, speed_map=speed_map, measure_speed=measure_speed,
        )
        if not no_zapret and (update_zapret or should_apply):
            update_zapret_list(curl, powershell, zapret_dir, prompt_if_missing=update_zapret, verbose=verbose)
        return code

    sources = {}
    results = []
    context = ssl.create_default_context()

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        host_list_futures = []
        discussion_futures = []
        if not dns_only:
            host_list_futures = [
                pool.submit(host_list, curl, label, url, listed_hosts_ips)
                for label, url in HOST_LISTS.items()
            ]
            discussion_futures = [
                pool.submit(host_list, curl, label, url, discussion_ips)
                for label, url in DISCUSSIONS.items()
            ]

        print("Поиск     · приоритетные источники…", flush=True)
        priority_candidates = {}
        priority_domains = ("open.spotify.com", "spclient.wg.spotify.com")
        priority_queries = [
            (name, "wire_doh", endpoint_info, domain,
             pool.submit(lookup, powershell, curl, domain, name, "wire_doh", endpoint_info, interface, context))
            for name, endpoint_info in PRIORITY_DOH.items()
            for domain in priority_domains
        ]
        for source, _, _, domain, future in priority_queries:
            addresses, error = future.result()
            if verbose:
                answer = error or ", ".join(sorted(addresses)) or "нет IPv4"
                print(f"  {source} · {domain}: {answer}")
            for ip in sorted(addresses - excluded):
                sources.setdefault(ip, {})[source] = None
                priority_candidates.setdefault(ip, set()).update(TARGETS)

        if not dns_only:
            for ip in PRIORITY_IPS:
                if ip not in excluded:
                    sources.setdefault(ip, {})["Приоритетный список"] = None
                    priority_candidates[ip] = set(TARGETS)

        if priority_candidates:
            print(f"Проверка  · приоритетных адресов: {len(priority_candidates)}", flush=True)
            scan_candidates(pool, curl, priority_candidates, results, timeout, verbose, interface)
            results = confirm_winner(
                pool, curl, results, timeout, verbose, interface,
                speed_map=speed_map, measure_speed=measure_speed,
            )

        best, _ = best_ip(results, speed_map)
        if not can_finish_early(results, best):
            print("Поиск     · DNS и DoH…", flush=True)
            dns_specs = [
                (SYSTEM_DNS, "system", None),
                (SMART_DNS, "smart", None),
                (LOCAL, "local", None),
                *((name, "wire_doh", ep) for name, ep in WIRE_DOH.items()),
            ]
            queries = [
                (source, kind, domain,
                 pool.submit(lookup, powershell, curl, domain, source, kind, ep, interface, context))
                for source, kind, ep in dns_specs
                for domain in DISCOVERY_DOMAINS
            ]
            candidate_domains = {}
            for source, kind, domain, future in queries:
                addresses, error = future.result()
                if verbose:
                    answer = error or ", ".join(sorted(addresses)) or "нет IPv4"
                    print(f"  {source} · {domain}: {answer}")
                for ip in sorted(addresses - excluded):
                    sources.setdefault(ip, {})[source] = None
                    domains = (domain,) if kind == "wire_doh" else TARGETS
                    candidate_domains.setdefault(ip, set()).update(domains)

            print(f"Проверка  · адресов из DNS: {len(candidate_domains)}", flush=True)
            scan_candidates(pool, curl, candidate_domains, results, timeout, verbose, interface)
            results = confirm_winner(
                pool, curl, results, timeout, verbose, interface,
                speed_map=speed_map, measure_speed=measure_speed,
            )

        best, _ = best_ip(results, speed_map)
        if not dns_only and not can_finish_early(results, best):
            unavailable = 0
            stages = [
                ("Поиск     · открытые списки…", [future.result() for future in host_list_futures]),
                (f"Проверка  · резервный список: {len(PUBLISHED_CANDIDATES)} IP",
                 [("Встроенный список", PUBLISHED_CANDIDATES, ""), *(future.result() for future in discussion_futures)]),
            ]
            for index, (banner, lists) in enumerate(stages):
                print(banner, flush=True)
                candidates = {}
                for label, addresses, error in lists:
                    if error:
                        unavailable += 1
                    if verbose:
                        print(f"  {label} · {error or ', '.join(addresses) or 'нет IPv4'}", flush=True)
                    for ip in addresses:
                        if ip not in excluded:
                            sources.setdefault(ip, {})[label] = None
                            candidates[ip] = TARGETS
                if index == 1:
                    for name, ep in DOH_RESOLVERS.items():
                        for domain in DISCOVERY_DOMAINS:
                            addresses, _ = doh_lookup(curl, domain, ep, interface)
                            for ip in sorted(addresses - excluded):
                                sources.setdefault(ip, {})[name] = None
                                if candidates.get(ip) is not TARGETS:
                                    candidates.setdefault(ip, set()).add(domain)
                    for domain, reserve_ips in RESERVE_DNS.items():
                        for ip in reserve_ips:
                            if ip not in excluded:
                                sources.setdefault(ip, {})["Резервный DNS"] = None
                                if candidates.get(ip) is not TARGETS:
                                    candidates.setdefault(ip, set()).add(domain)
                scan_candidates(pool, curl, candidates, results, timeout, verbose, interface)
                results = confirm_winner(
                    pool, curl, results, timeout, verbose, interface,
                    speed_map=speed_map, measure_speed=measure_speed,
                )
                best, _ = best_ip(results, speed_map)
                if can_finish_early(results, best):
                    break
            if unavailable:
                print(f"Источники · недоступно: {unavailable}", flush=True)

    code = finish_search(
        curl, results, sources, should_apply, verbose,
        timeout=timeout, interface=interface, speed_map=speed_map, measure_speed=measure_speed,
    )
    if not no_zapret and (update_zapret or should_apply):
        update_zapret_list(curl, powershell, zapret_dir, prompt_if_missing=update_zapret, verbose=verbose)
    return code


def interactive_menu(curl, powershell, *, no_remote_config=False, verbose=False):
    while True:
        cfg = load_user_config()
        saved_zapret = cfg.get("zapret_dir") or "не задана (автопоиск)"
        print("\n==================================================")
        print(f"  Spotify IP Search v{VERSION}  |  Меню управления")
        print("==================================================")
        print("  1. Найти лучший IP и применить (hosts + кэш + Zapret)")
        print("  2. Проверить доступные IP без записи (preview)")
        print("  3. Проверить конкретный IP вручную")
        print("  4. Обновить list-general.txt в Zapret")
        print(f"  5. Выбрать папку Zapret ({saved_zapret})")
        print("  6. Очистить веб-кэш Spotify и кэш DNS")
        print("  7. Показать текущие записи Spotify в hosts")
        print("  8. Удалить записи Spotify из hosts (откат)")
        print("  0. Выход")
        print("==================================================")
        try:
            choice = input("Выберите действие [0-8]: ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        print()
        if choice == "0":
            return 0
        if choice == "1":
            run_search_workflow(
                curl, powershell, should_apply=True, no_remote_config=no_remote_config, verbose=verbose,
            )
        elif choice == "2":
            run_search_workflow(
                curl, powershell, should_apply=False, no_remote_config=no_remote_config, verbose=True, no_zapret=True,
            )
        elif choice == "3":
            try:
                raw_ip = input("Введите IPv4 для проверки: ").strip()
            except (EOFError, KeyboardInterrupt):
                continue
            ip = public_ipv4(raw_ip)
            if not ip:
                print("Ошибка: ожидается корректный публичный IPv4.")
            else:
                run_search_workflow(
                    curl, powershell, should_apply=False, selected_ip=ip,
                    no_remote_config=no_remote_config, verbose=True, no_zapret=True,
                )
        elif choice == "4":
            load_sources_config(curl, use_remote=not no_remote_config, verbose=verbose)
            update_zapret_list(curl, powershell, prompt_if_missing=True, verbose=True)
        elif choice == "5":
            resolved = pick_zapret_folder(powershell)
            if resolved:
                cfg["zapret_dir"] = str(resolved[0])
                save_user_config(cfg)
                print(f"Zapret    · папка сохранена: {resolved[0]}")
            else:
                print("Zapret    · папка не выбрана или в ней нет list-general.txt.")
        elif choice == "6":
            clear_cache_and_dns()
        elif choice == "7":
            show_current_hosts()
        elif choice == "8":
            restore_hosts()
        else:
            print("Неверный выбор. Введите цифру от 0 до 8.")


def main():
    setup_console()
    raw_args = sys.argv[1:]
    if len(raw_args) >= 1 and raw_args[0] == "--write-hosts":
        return write_hosts_child(raw_args[1:], restore=False)
    if len(raw_args) >= 1 and raw_args[0] == "--write-hosts-restore":
        return write_hosts_child([], restore=True)

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--menu", action="store_true", help="открыть интерактивное меню управления")
    parser.add_argument("--dns-only", action="store_true", help="пропустить списки адресов и обсуждения на GitHub")
    parser.add_argument("--exclude", metavar="IP", action="append", default=[],
                        help="пропустить старый IPv4 (можно указать несколько раз)")
    parser.add_argument("--check-ip", metavar="IP", help="проверить один IPv4 на всех доменах Spotify")
    parser.add_argument("--apply", action="store_true", help="обновить hosts и очистить веб-кэш Spotify и DNS")
    parser.add_argument("--preview", action="store_true", help="показать результат без записи в hosts")
    parser.add_argument("--restore", action="store_true", help="удалить записи Spotify из hosts и сбросить DNS")
    parser.add_argument("--clear-cache", action="store_true", help="очистить только веб-кэш Spotify и сбросить DNS")
    parser.add_argument("--show-hosts", action="store_true", help="показать текущие записи Spotify в файле hosts")
    parser.add_argument("--update-zapret", action="store_true", help="обновить list-general.txt в папке zapret")
    parser.add_argument("--zapret-only", action="store_true", help="только обновить list-general.txt в папке zapret")
    parser.add_argument("--zapret-dir", metavar="PATH", help="указать путь к папке zapret или файлу list-general.txt")
    parser.add_argument("--no-zapret", action="store_true", help="не обновлять list-general.txt в zapret")
    parser.add_argument("--ignore-tunnel", action="store_true", help="проверять через текущий маршрут без обхода TUN")
    parser.add_argument("--no-remote-config", action="store_true", help="не загружать обновлённый sources.json с GitHub")
    parser.add_argument("--no-speed-test", action="store_true", help="пропустить замер скорости загрузки на финалистах")
    parser.add_argument("--verbose", action="store_true", help="показать результат каждого запроса")
    parser.add_argument("--no-pause", action="store_true", help="не ждать нажатия Enter перед выходом")
    parser.add_argument("--timeout", type=int, choices=range(2, 16), metavar="2–15", default=5,
                        help="лимит на одну HTTPS-проверку в секундах (по умолчанию 5)")
    args = parser.parse_args(raw_args)

    if args.apply and args.preview:
        parser.error("флаги --apply и --preview нельзя указывать вместе")
    if args.update_zapret and args.no_zapret:
        parser.error("флаги --update-zapret и --no-zapret нельзя указывать вместе")

    curl = shutil.which("curl.exe") or shutil.which("curl")
    powershell = shutil.which("powershell.exe")
    if not curl or not powershell:
        parser.exit(2, "Для запуска нужны curl.exe и Windows PowerShell.\n")

    if args.menu:
        return interactive_menu(curl, powershell, no_remote_config=args.no_remote_config, verbose=args.verbose)

    if args.show_hosts:
        return show_current_hosts()

    if args.clear_cache:
        return clear_cache_and_dns()

    if args.restore:
        code = restore_hosts()
        if len(raw_args) == 0 and not args.no_pause:
            pause_at_exit()
        return code

    if args.zapret_only:
        load_sources_config(curl, use_remote=not args.no_remote_config, verbose=args.verbose)
        return update_zapret_list(
            curl, powershell, args.zapret_dir, prompt_if_missing=True, verbose=args.verbose,
        )

    excluded = {public_ipv4(ip) for ip in args.exclude}
    if None in excluded:
        parser.error("--exclude ожидает публичный IPv4")

    selected_ip = public_ipv4(args.check_ip) if args.check_ip is not None else None
    if args.check_ip is not None and (selected_ip is None or selected_ip in excluded):
        parser.error("--check-ip ожидает публичный IPv4, которого нет в --exclude")

    should_apply = not args.preview and (args.apply or len(raw_args) == 0)
    code = run_search_workflow(
        curl, powershell,
        should_apply=should_apply,
        dns_only=args.dns_only,
        excluded=excluded,
        selected_ip=selected_ip,
        ignore_tunnel=args.ignore_tunnel,
        no_remote_config=args.no_remote_config,
        no_speed_test=args.no_speed_test,
        verbose=args.verbose,
        timeout=args.timeout,
        update_zapret=args.update_zapret,
        no_zapret=args.no_zapret,
        zapret_dir=args.zapret_dir,
    )
    if len(raw_args) == 0 and not args.no_pause:
        pause_at_exit()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
