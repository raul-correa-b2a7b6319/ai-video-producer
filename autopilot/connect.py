"""Pull your own post stats straight from YouTube and Instagram into a CSV. Read only: nothing here can post.

Keys are read from environment variables, never from a file in this folder and never from a chat:
  YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN
  INSTAGRAM_TOKEN
TikTok isn't here on purpose: its API leaves out watch time and needs an app review, so use the CSV from TikTok Studio.
"""
import csv
import os
import re
from datetime import date

import requests

COLS = ["platform", "post_id", "title", "posted_at", "duration_s", "views", "likes", "comments", "shares", "saves", "reach",
        "avg_watch_s", "avg_watch_pct", "follows"]
YT_SCOPES = "https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/yt-analytics.readonly"


def _need(*names):
    missing = [n for n in names if not os.environ.get(n)]
    if missing:
        raise SystemExit(f"Set {', '.join(missing)} first (see README, Connect the accounts).")
    return [os.environ[n] for n in names]


def _get(url, params, token=None):
    r = requests.get(url, params=params, headers={"Authorization": f"Bearer {token}"} if token else {}, timeout=30)
    if r.status_code != 200:
        try:
            msg = r.json()["error"]["message"]
        except Exception:
            msg = "no details"
        raise RuntimeError(f"{url.split('/')[2]} answered {r.status_code}: {msg}")      # never prints the token
    return r.json()


def _seconds(iso):
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else None


def youtube():
    cid, sec, ref = _need("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30,
                      data={"client_id": cid, "client_secret": sec, "refresh_token": ref, "grant_type": "refresh_token"})
    if r.status_code != 200:
        raise RuntimeError("Google refused the sign-in. Run the login step again.")
    tok = r.json()["access_token"]
    api = "https://www.googleapis.com/youtube/v3/"
    ch = _get(api + "channels", {"part": "contentDetails", "mine": "true"}, tok)["items"][0]
    up, page, ids = ch["contentDetails"]["relatedPlaylists"]["uploads"], None, []
    while True:
        d = _get(api + "playlistItems", {"part": "contentDetails", "playlistId": up, "maxResults": 50, **({"pageToken": page} if page else {})}, tok)
        ids += [i["contentDetails"]["videoId"] for i in d["items"]]
        page = d.get("nextPageToken")
        if not page:
            break
    rows = {}
    for i in range(0, len(ids), 50):
        for v in _get(api + "videos", {"part": "snippet,contentDetails,statistics", "id": ",".join(ids[i:i + 50])}, tok)["items"]:
            s = v["statistics"]
            rows[v["id"]] = {"platform": "youtube", "post_id": v["id"], "title": v["snippet"]["title"], "posted_at": v["snippet"]["publishedAt"],
                             "duration_s": _seconds(v["contentDetails"]["duration"]), "views": s.get("viewCount"), "likes": s.get("likeCount"),
                             "comments": s.get("commentCount")}
        d = _get("https://youtubeanalytics.googleapis.com/v2/reports",
                 {"ids": "channel==MINE", "startDate": "2020-01-01", "endDate": date.today().isoformat(), "dimensions": "video",
                  "metrics": "views,averageViewDuration,averageViewPercentage,shares,subscribersGained",
                  "filters": "video==" + ",".join(ids[i:i + 50]), "maxResults": 50, "sort": "-views"}, tok)
        for vid, _, dur, pct, sh, subs in d.get("rows", []):
            if vid in rows:
                rows[vid].update(avg_watch_s=dur, avg_watch_pct=pct, shares=sh, follows=subs)
    return list(rows.values())


def instagram():
    tok, = _need("INSTAGRAM_TOKEN")
    base, who, rows = "https://graph.instagram.com/", "me", []
    if not tok.startswith("IG"):                                    # Unified login, the only kind new Meta apps can make
        base = "https://graph.facebook.com/v26.0/"
        mine = _get(base + "me/assigned_instagram_accounts", {"fields": "id,username"}, tok).get("data", [])
        want = os.environ.get("INSTAGRAM_USERNAME", "").lower()
        pick = next((x for x in mine if want and x.get("username", "").lower() == want), mine[0] if len(mine) == 1 else None)
        if not pick:
            raise RuntimeError("This token has no single Instagram account on it. Make it again and share only your brand's account, or set INSTAGRAM_USERNAME.")
        who = pick["id"]
    d = _get(f"{base}{who}/media", {"fields": "id,caption,media_product_type,timestamp,like_count,comments_count", "limit": 50}, tok)
    while True:
        for m in d["data"]:
            if m.get("media_product_type") != "REELS":
                continue
            ins = _get(f"{base}{m['id']}/insights", {"metric": "views,reach,saved,shares,ig_reels_avg_watch_time"}, tok)["data"]
            val = {x["name"]: x["values"][0]["value"] for x in ins if x.get("values")}
            ms = val.get("ig_reels_avg_watch_time")
            rows.append({"platform": "instagram", "post_id": m["id"], "title": (m.get("caption") or "").split("\n")[0], "posted_at": m["timestamp"],
                         "views": val.get("views"), "reach": val.get("reach"), "saves": val.get("saved"), "shares": val.get("shares"),
                         "likes": m.get("like_count"), "comments": m.get("comments_count"), "avg_watch_s": ms / 1000 if ms else None})
        after = d.get("paging", {}).get("cursors", {}).get("after") if d.get("paging", {}).get("next") else None
        if not after:
            return rows
        d = _get(f"{base}{who}/media", {"fields": "id,caption,media_product_type,timestamp,like_count,comments_count", "limit": 50, "after": after}, tok)


def pull(platform, out_dir):
    rows = {"youtube": youtube, "instagram": instagram}[platform]()
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{platform}_{date.today().isoformat()}.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows([{k: ("" if r.get(k) is None else r[k]) for k in COLS} for r in rows])
    return path


def login_youtube():
    """Opens Google's own sign-in in your browser and prints the refresh token to save as a secret. Run it on your computer."""
    import base64
    import hashlib
    import secrets
    import webbrowser
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from urllib.parse import parse_qs, urlencode, urlparse
    cid, sec = _need("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET")
    state, ver, got = secrets.token_urlsafe(16), secrets.token_urlsafe(48), {}

    class Back(BaseHTTPRequestHandler):
        def do_GET(self):
            q = parse_qs(urlparse(self.path).query)
            if q.get("state") == [state]:
                got.update(q)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab.")

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), Back)
    back = f"http://127.0.0.1:{srv.server_port}"
    chal = base64.urlsafe_b64encode(hashlib.sha256(ver.encode()).digest()).rstrip(b"=").decode()
    webbrowser.open("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(
        {"client_id": cid, "redirect_uri": back, "response_type": "code", "scope": YT_SCOPES, "access_type": "offline", "prompt": "consent",
         "state": state, "code_challenge": chal, "code_challenge_method": "S256"}))
    print("Sign in to your YouTube account in the browser window that just opened.")
    while "code" not in got and "error" not in got:
        srv.handle_request()
    if "error" in got:
        raise SystemExit("Google sign-in was cancelled.")
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={"client_id": cid, "client_secret": sec, "code": got["code"][0],
                      "code_verifier": ver, "grant_type": "authorization_code", "redirect_uri": back})
    r.raise_for_status()
    print("Save this as the secret YOUTUBE_REFRESH_TOKEN. Don't paste it in a chat or a doc:\n" + r.json()["refresh_token"])
