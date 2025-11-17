import requests

def get_location():
    """
    Safely fetches location data from ipinfo.io.
    Returns city, state, latitude, longitude if successful.
    Otherwise, returns None for each.
    """
    try:
        res = requests.get("https://ipinfo.io/", timeout=5)
        if res.status_code == 200:
            data = res.json()
            city = data.get("city", "Unknown")
            state = data.get("region", "Unknown")
            location = data.get("loc", "0,0").split(",")
            lat, log = location[0], location[1]
            return city, state, lat, log
        else:
            print("⚠️ Failed to fetch location, status:", res.status_code)
    except Exception as e:
        print("⚠️ Could not fetch location:", e)

    # Return fallback values if API fails
    return None, None, None, None


# Optional: only call when you actually need the location
city, state, lat, log = get_location()
