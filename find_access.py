import os, sys
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

TOUR_PAGE_URL = "https://youraudiotour.com/tours/cresson-sanatorium-prison-history-audio-tour/"

def get_code():
    code = os.getenv("ACCESS_CODE") or (sys.argv[1] if len(sys.argv) > 1 else None)
    if not code:
        print("Usage: python find_access.py <ACCESS_CODE>   (or set ACCESS_CODE)")
        sys.exit(1)
    return code

def main():
    code = get_code()

    s = requests.Session()
    # Mild browsery headers
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:144.0) Gecko/20100101 Firefox/144.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    })

    # OPTIONAL: if you paste your browser's Cookie header in env RAW_COOKIE, we'll reuse that session
    raw_cookie = os.getenv("RAW_COOKIE")
    if raw_cookie:
        s.headers["Cookie"] = raw_cookie

    # 1) GET the tour page to fetch hidden fields
    r = s.get(TOUR_PAGE_URL, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")

    # Find the unlock form (or just fall back to /unlock)
    form = None
    for f in soup.find_all("form"):
        action = (f.get("action") or "")
        has_unlock = f.find("input", {"name": "unlock[access_code]"})
        if "unlock" in action or has_unlock:
            form = f
            break

    post_url = urljoin(TOUR_PAGE_URL, form.get("action") if form and form.get("action") else "/unlock")

    # Hidden inputs we need
    token_input = soup.find("input", {"name": "authenticity_token"})
    authenticity_token = token_input.get("value") if token_input else None

    tour_id_input = soup.find("input", {"name": "tour_id"})
    tour_id = (tour_id_input.get("value") if tour_id_input else None)
    # If page gives 0/empty, override with known id from your cURL
    if not tour_id or tour_id == "0":
        tour_id = "3563"


    # Debug: show what we found
    print("Form action:", post_url)
    print("authenticity_token found:", bool(authenticity_token))
    print("tour_id:", tour_id)

    if not authenticity_token:
        # Fallback to meta csrf (sometimes acceptable)
        meta_csrf = soup.find("meta", {"name": "csrf-token"})
        authenticity_token = meta_csrf.get("content") if meta_csrf else None
        print("meta csrf used instead:", bool(authenticity_token))

    if not authenticity_token:
        print("No authenticity_token found. The page may render the form via JS.")
        sys.exit(1)

    # 2) POST exactly what your cURL showed
    data = {
        "authenticity_token": authenticity_token,
        "unlock[access_code]": code,
        "tour_id": tour_id or "3563",  # fallback based on your cURL
        "commit": "Unlock",
    }

    # Headers that matched your browser request
    headers = {
        "Origin": "https://youraudiotour.com",
        "Referer": TOUR_PAGE_URL,
        "Content-Type": "application/x-www-form-urlencoded",
        # Optional: some apps prefer Turbo stream accept
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    resp = s.post(post_url, data=data, headers=headers, timeout=30, allow_redirects=True)

    print("POST status:", resp.status_code)
    print("Final URL:", resp.url)
    print("History:", [h.status_code for h in resp.history])
    print("Body preview:", resp.text[:400].replace("\n", " ") + ("..." if len(resp.text) > 400 else ""))

    tl = resp.text.lower()
    if "tour code not found" in tl or "invalid" in tl:
        print("Result: invalid/unauthorized code.")
    elif resp.history and any(h.status_code in (301, 302) for h in resp.history):
        print("Result: redirected (possibly success).")
    elif any(x in tl for x in ("unlocked", "access granted", "code accepted")):
        print("Result: success.")
    else:
        print("Result: ambiguous.")
        if resp.status_code == 404:
            print("Tip: ensure you're using the same session as your browser via RAW_COOKIE (see below).")

if __name__ == "__main__":
    main()
