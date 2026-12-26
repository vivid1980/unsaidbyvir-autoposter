"""
One-time helper script:
1. Short-lived User Token -> Long-lived User Token (60 days)
2. Fetches your Facebook Page ID, Never-Expiring Page Access Token, and Instagram User ID.

Run locally:
    python get_long_token.py
"""

import getpass
import sys
import requests

GRAPH_API_VERSION = "v21.0"
BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"


def main():
    print("\n=== Unsaidbyvir: Meta Token & ID Setup Helper ===\n")
    app_id = input("1. Meta App ID (ShayariAutoPoster -> App settings -> Basic): ").strip()
    app_secret = input("2. Meta App Secret (click Show, copy & paste): ").strip()
    print(f"   -> Received App Secret ({len(app_secret)} characters)")
    short_token = input("3. Short-lived User Access Token (starts with EAA...): ").strip()
    print(f"   -> Received Token ({len(short_token)} characters)")

    if not app_id or not app_secret or not short_token:
        print("\nError: All 3 values are required.")
        sys.exit(1)

    print("\nExchanging for long-lived User Access Token...")
    r = requests.get(
        f"{BASE_URL}/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token",
            "client_id": app_id,
            "client_secret": app_secret,
            "fb_exchange_token": short_token,
        },
        timeout=30,
    )
    data = r.json()
    if "access_token" not in data:
        print("Failed to exchange token:", data)
        sys.exit(1)

    long_user_token = data["access_token"]

    print("Fetching your Facebook Pages and linked Instagram accounts...")
    r2 = requests.get(
        f"{BASE_URL}/me/accounts",
        params={
            "fields": "id,name,access_token,instagram_business_account{id,username}",
            "access_token": long_user_token,
        },
        timeout=30,
    )
    pages_data = r2.json()
    pages = pages_data.get("data", [])

    if not pages:
        print("No Facebook Pages found! Response:", pages_data)
        print("Make sure you selected your 'Unsaidbyvir' page when generating the token.")
        sys.exit(1)

    print("\n=== FOUND ACCOUNTS ===\n")
    for idx, page in enumerate(pages, 1):
        ig = page.get("instagram_business_account") or {}
        print(f"Page #{idx}: {page.get('name')}")
        print(f"  FB_PAGE_ID       = {page.get('id')}")
        print(f"  IG_USER_ID       = {ig.get('id', 'NOT LINKED')}")
        print(f"  IG_USERNAME      = @{ig.get('username', 'N/A')}")
        print(f"  META_PAGE_TOKEN  = {page.get('access_token')}")
        print("-" * 60)

    print("\nSave these 3 values in your GitHub Repository Secrets (NEVER share them publicly):")
    print("  1. META_PAGE_TOKEN")
    print("  2. FB_PAGE_ID")
    print("  3. IG_USER_ID")
    print("\n(Good news: A Page token derived from a long-lived User token does NOT expire!)\n")


if __name__ == "__main__":
    main()
