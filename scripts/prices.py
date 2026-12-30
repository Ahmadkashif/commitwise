"""Ask Microsoft's public price service what a commitment costs, as a share of the normal price.

Usage: uv run python scripts/prices.py     (one request for each machine type; no key needed)
"""
import json
import time
import urllib.parse
import urllib.request

HOURS = {"1 Year": 8760, "3 Years": 26280}
for sku in ("Standard_D4s_v5", "Standard_E4s_v5", "Standard_F4s_v2", "Standard_B2ms"):
    q = {"api-version": "2023-01-01-preview", "$filter": f"armRegionName eq 'eastus' and armSkuName eq '{sku}' and serviceName eq 'Virtual Machines'"}
    req = urllib.request.Request("https://prices.azure.com/api/retail/prices?" + urllib.parse.urlencode(q), headers={"User-Agent": "commitwise-research/0.1"})
    items = [i for i in json.load(urllib.request.urlopen(req, timeout=60))["Items"] if "Windows" not in i["productName"] and i["skuName"].lower().find("spot") < 0 and i["skuName"].lower().find("low priority") < 0]
    normal = next(i for i in items if i["type"] == "Consumption")
    # The service gives a reservation as one amount. Read as the total for the term, it fits the savings plan prices.
    out = {"reservation " + i["reservationTerm"]: i["retailPrice"] / HOURS[i["reservationTerm"]] / normal["retailPrice"] for i in items if i["type"] == "Reservation" and i["reservationTerm"] in HOURS}
    out |= {"savings plan " + s["term"]: s["retailPrice"] / normal["retailPrice"] for s in normal.get("savingsPlan", [])}
    print(sku, {k: round(v, 3) for k, v in sorted(out.items())})
    time.sleep(1)
