"""Associate a pre-registered DuckDNS subdomain with a static Azure IPv4."""
import argparse
import getpass
import ipaddress
import re
import socket
import sys
import time
import urllib.parse
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("domain")
    parser.add_argument("ip", type=ipaddress.IPv4Address)
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.duckdns\.org", args.domain):
        parser.error("Expected one DuckDNS subdomain")
    if not args.ip.is_global or args.ip.is_multicast:
        parser.error("A public unicast IP is required")
    if args.update:
        if not sys.stdin.isatty():
            raise SystemExit("Run interactively to protect the token")
        token = getpass.getpass("DuckDNS token: ")
        if not token:
            raise SystemExit("Missing token")
        query = urllib.parse.urlencode({"domains": args.domain.split(".")[0], "ip": str(args.ip), "token": token})
        try:
            with urllib.request.build_opener(NoRedirect).open("https://www.duckdns.org/update?" + query, timeout=15) as response:
                ok = response.read(16).strip() == b"OK"
        except Exception:
            raise SystemExit("DuckDNS update failed. Check connectivity and account.") from None
        if not ok:
            raise SystemExit("DuckDNS rejected the update")
    for attempt in range(30 if args.update else 1):
        try:
            addresses = {info[4][0] for info in socket.getaddrinfo(args.domain, 443)}
            if addresses == {str(args.ip)}:
                print("DNS matches", args.domain, args.ip)
                return
        except socket.gaierror:
            pass
        if args.update:
            time.sleep(5)
    raise SystemExit("DNS not ready. Check A records, stale AAAA records and propagation before Certbot.")


if __name__ == "__main__":
    main()
