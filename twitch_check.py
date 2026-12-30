"""Check a Twitch username. Usage: python twitch_check.py name1 [name2 ...]
Watch: python twitch_check.py --watch name1 [name2 ...]  (checks every 5 min)
Optional env var DISCORD_WEBHOOK_URL for Discord alerts.Needs env vars TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET."""
import json, os, re, sys, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def get_token(cid, secret):
    data = urlencode({"client_id": cid, "client_secret": secret,
                      "grant_type": "client_credentials"}).encode()
    with urlopen("https://id.twitch.tv/oauth2/token", data, timeout=10) as r:
        return json.load(r)["access_token"]


def check(name, cid, token):
    if not re.fullmatch(r"[A-Za-z0-9_]{4,25}", name):
        return "invalid (4-25 letters, digits or _)"
    req = Request("https://api.twitch.tv/helix/users?" + urlencode({"login": name.lower()}),
                  headers={"Client-Id": cid, "Authorization": f"Bearer {token}"})
    with urlopen(req, timeout=10) as r:
        users = json.load(r)["data"]
    return "taken" if users else "possibly available"


def alert(msg):
    print("\a" + msg, flush=True)  # \a = terminal beep
    hook = os.environ.get("DISCORD_WEBHOOK_URL")
    if not hook:
        return
    req = Request(hook, json.dumps({"content": msg}).encode(),
                  {"Content-Type": "application/json", "User-Agent": "twitch-check"})
    try:
        urlopen(req, timeout=10).close()
    except OSError as e:
        print(f"Discord alert failed: {e}")


def watch(names, cid, secret, interval=300):
    token, seen = None, {}
    while names:
        for name in names:
            try:
                token = token or get_token(cid, secret)
                result = check(name, cid, token)
            except OSError as e:  # network error or expired token: retry next round
                token = None
                print(f"{name}: error ({e})", flush=True)
                continue
            print(f"{time.strftime('%H:%M:%S')} {name}: {result}", flush=True)
            if result == "possibly available" and seen.get(name) != result:
                alert(f"Twitch name '{name}' may be available! https://www.twitch.tv/settings/profile")
            seen[name] = result
        time.sleep(interval)


if __name__ == "__main__":
    args = sys.argv[1:]
    watching = "--watch" in args
    names = [a for a in args if a != "--watch"]
    cid = os.environ.get("TWITCH_CLIENT_ID")
    secret = os.environ.get("TWITCH_CLIENT_SECRET")
    if not names or not cid or not secret:
        sys.exit(__doc__)
    if watching:
        try:
            watch(names, cid, secret)
        except KeyboardInterrupt:
            sys.exit()
    else:
        token = get_token(cid, secret)
        for name in names:
            print(f"{name}: {check(name, cid, token)}")
