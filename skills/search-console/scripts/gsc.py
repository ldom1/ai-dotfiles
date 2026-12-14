#!/usr/bin/env python3
"""Read-only Google Search Console client (stdlib only).

Config: ~/.config/gsc/credentials.json (OAuth "Desktop app" client JSON),
        ~/.config/gsc/token.json (written by `auth`).
"""

import argparse
import datetime as dt
import http.server
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import NoReturn

CONFIG = Path.home() / ".config" / "gsc"
CREDS = CONFIG / "credentials.json"
TOKEN = CONFIG / "token.json"
SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
PORT = 8765
REDIRECT = f"http://127.0.0.1:{PORT}/"
API = "https://searchconsole.googleapis.com"


def die(msg, code=1) -> NoReturn:
    """Print an error to stderr and exit with `code`."""
    print(f"gsc: {msg}", file=sys.stderr)
    sys.exit(code)


def client():
    """Return the OAuth client id and secret from the credentials file."""
    if not CREDS.exists():
        die(f"missing {CREDS} — create an OAuth 'Desktop app' client and save its JSON there", 3)
    data = json.loads(CREDS.read_text())
    c = data.get("installed") or data.get("web")
    if not c:
        die(f"{CREDS}: not an OAuth client JSON")
    return c["client_id"], c["client_secret"]


def post_form(url, fields):
    """POST form fields to the token endpoint and return the JSON answer."""
    req = urllib.request.Request(url, urllib.parse.urlencode(fields).encode())
    try:
        with urllib.request.urlopen(req) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        if "invalid_grant" in body:
            die(
                "refresh token expired or revoked (Testing apps expire after 7 days)"
                " — run: gsc.py auth",
                3,
            )
        die(f"token endpoint HTTP {e.code}: {body}")


def exchange(code):
    """Trade an authorization code for a refresh token and save it."""
    cid, secret = client()
    tok = post_form(
        "https://oauth2.googleapis.com/token",
        {
            "code": code,
            "client_id": cid,
            "client_secret": secret,
            "redirect_uri": REDIRECT,
            "grant_type": "authorization_code",
        },
    )
    if "refresh_token" not in tok:
        die(f"no refresh_token in response: {sorted(tok)}")
    CONFIG.mkdir(parents=True, exist_ok=True)
    TOKEN.write_text(json.dumps({"refresh_token": tok["refresh_token"]}))
    TOKEN.chmod(0o600)
    print(f"gsc: token saved to {TOKEN}")


def code_from_url(url):
    """Return the `code` query parameter of the redirect URL."""
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    if "error" in q:
        die(f"consent refused: {q['error'][0]}")
    code = q.get("code", [None])[0]
    if not code:
        die("no ?code= in that URL")
    return code


def cmd_auth(args):
    """Run the OAuth sign-in, by loopback server or by a pasted redirect URL."""
    if args.url:  # fallback: browser could not reach the loopback server (e.g. WSL)
        exchange(code_from_url(args.url))
        return
    cid, _ = client()
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(
        {
            "client_id": cid,
            "redirect_uri": REDIRECT,
            "response_type": "code",
            "scope": SCOPE,
            "access_type": "offline",
            "prompt": "consent",
        }
    )
    print(f"Open this URL and sign in:\n\n{url}\n")
    print(
        "If the browser then shows 'connection refused', copy its address bar and run:\n"
        "  gsc.py auth --url '<that URL>'\n"
    )
    webbrowser.open(url)
    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        """Capture the OAuth redirect and show a done page."""

        def do_GET(self):  # pylint: disable=invalid-name  # http.server dispatches on this name
            """Store the request path and answer with a done message."""
            got["url"] = self.path
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"gsc: done, you can close this tab.")

        def log_message(self, *_):
            """Silence the request log."""

    try:
        srv = http.server.HTTPServer(("127.0.0.1", PORT), Handler)
    except OSError as e:
        die(f"port {PORT} busy ({e.strerror}) — stop the other `gsc.py auth` or use --url")
    with srv:
        while "url" not in got:
            srv.handle_request()
    exchange(code_from_url(got["url"]))


def access_token():
    """Return a fresh access token from the stored refresh token."""
    cid, secret = client()
    if not TOKEN.exists():
        die("not authenticated — run: gsc.py auth", 3)
    tok = post_form(
        "https://oauth2.googleapis.com/token",
        {
            "refresh_token": json.loads(TOKEN.read_text())["refresh_token"],
            "client_id": cid,
            "client_secret": secret,
            "grant_type": "refresh_token",
        },
    )
    return tok["access_token"]


def call(path, body=None):
    """Call the Search Console API (POST when `body` is given) and return the JSON."""
    req = urllib.request.Request(
        API + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {access_token()}", "Content-Type": "application/json"},
    )
    for attempt in range(3):  # URL Inspection returns transient 500s
        try:
            with urllib.request.urlopen(req) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 2:
                die(f"{path} HTTP {e.code}: {e.read().decode()}")
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("unreachable: the last attempt exits through die()")


def site_path(site):
    """Return the API path of a property."""
    return "/webmasters/v3/sites/" + urllib.parse.quote(site, safe="")


def cmd_sites(_):
    """Print each property with its permission level."""
    for s in call("/webmasters/v3/sites").get("siteEntry", []):
        print(f"{s['siteUrl']}\t{s['permissionLevel']}")


def cmd_query(args):
    """Print search analytics rows as TSV."""
    end = args.end or (dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=3)).isoformat()
    start = args.start or (dt.date.fromisoformat(end) - dt.timedelta(days=27)).isoformat()
    dims = [d for d in args.dimensions.split(",") if d]
    body = {
        "startDate": start,
        "endDate": end,
        "dimensions": dims,
        "rowLimit": args.limit,
        "type": args.type,
    }
    if args.filter:
        body["dimensionFilterGroups"] = [
            {
                "filters": [
                    dict(zip(("dimension", "operator", "expression"), f.split(":", 2)))
                    for f in args.filter
                ]
            }
        ]
    rows = call(site_path(args.site) + "/searchAnalytics/query", body).get("rows", [])
    print(f"# {args.site} {start}..{end} type={args.type} rows={len(rows)}")
    print("\t".join(dims + ["clicks", "impressions", "ctr", "position"]))
    for r in rows:
        print(
            "\t".join(
                r.get("keys", [])
                + [
                    str(r["clicks"]),
                    str(r["impressions"]),
                    f"{r['ctr']:.4f}",
                    f"{r['position']:.1f}",
                ]
            )
        )


def cmd_inspect(args):
    """Print the URL inspection result."""
    res = call("/v1/urlInspection/index:inspect", {"inspectionUrl": args.url, "siteUrl": args.site})
    print(json.dumps(res.get("inspectionResult", res), indent=1))


def cmd_sitemaps(args):
    """Print the submitted sitemaps."""
    print(json.dumps(call(site_path(args.site) + "/sitemaps").get("sitemap", []), indent=1))


def main():
    """Parse the command line and run the chosen sub-command."""
    p = argparse.ArgumentParser(description="Read-only Google Search Console client")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("auth", help="one-time OAuth sign-in")
    a.add_argument("--url", help="paste the redirect URL when the loopback server was unreachable")
    a.set_defaults(fn=cmd_auth)

    sub.add_parser("sites", help="list properties and permission level").set_defaults(fn=cmd_sites)

    q = sub.add_parser("query", help="search analytics (TSV)")
    q.add_argument("site", help="property, e.g. sc-domain:example.com or https://example.com/")
    q.add_argument("--start", help="YYYY-MM-DD (default: end - 27 days)")
    q.add_argument("--end", help="YYYY-MM-DD (default: today - 3 days, data lags)")
    q.add_argument(
        "--dimensions",
        default="query",
        help="comma list: query,page,country,device,date,searchAppearance",
    )
    q.add_argument(
        "--filter",
        action="append",
        metavar="DIM:OP:EXPR",
        help=(
            "e.g. page:contains:/blog (OP: equals, contains, notEquals, notContains,"
            " includingRegex, excludingRegex); repeat = AND"
        ),
    )
    q.add_argument("--limit", type=int, default=100, help="rows, max 25000")
    q.add_argument("--type", default="web", help="web, image, video, news, discover, googleNews")
    q.set_defaults(fn=cmd_query)

    i = sub.add_parser("inspect", help="URL inspection: index status, canonical, crawl")
    i.add_argument("site")
    i.add_argument("url")
    i.set_defaults(fn=cmd_inspect)

    s = sub.add_parser("sitemaps", help="submitted sitemaps and their status")
    s.add_argument("site")
    s.set_defaults(fn=cmd_sitemaps)

    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
