"""Create the worked-example café through the running API and write its plan. Prints its id.

Usage: uv run --project ../backend python scripts/make_cafe.py [--no-run] [--base URL]
       [--point LAT,LON]   (also save the café's spot on the map)
"""

import sys
import time

import httpx

ARGS = sys.argv[1:]
BASE = (ARGS[ARGS.index("--base") + 1] if "--base" in ARGS else "http://127.0.0.1:8000").rstrip(
    "/"
) + "/api"
payload = {
    "business_type": "cafe",
    "description": "Kafe, Chilonzor tumani",
    "region": "Toshkent shahri",
    "district": "Chilonzor tumani",
    "legal_form": "mchj",
    "own_funds": 150_000_000,
    "loan_amount": 200_000_000,
    "collateral_value": 250_000_000,
    "overrides": {
        "assumptions": {
            "tax_regime": "turnover_tax",
            "avg_check": 60_000,
            "customers_per_day": {"bad": 45, "expected": 80, "good": 110},
            "cogs_share": 0.35,
            "monthly_payroll": 30_000_000,
            "employees": 5,
            "monthly_rent": 24_000_000,
            "monthly_other_costs": 6_000_000,
            "loan": {"annual_rate": 0.24},
        }
    },
}
with httpx.Client(timeout=60) as c:
    bid = c.post(f"{BASE}/businesses", json=payload).json()["business"]["id"]
    if "--point" in ARGS:
        lat, lon = (float(v) for v in ARGS[ARGS.index("--point") + 1].split(","))
        c.put(
            f"{BASE}/businesses/{bid}/site/point", json={"lat": lat, "lon": lon}
        ).raise_for_status()
    if "--no-run" not in sys.argv:
        c.post(f"{BASE}/businesses/{bid}/runs", json={})
        for _ in range(60):
            run = c.get(f"{BASE}/businesses/{bid}/runs/latest").json()["run"]
            if run and run["status"] != "running":
                break
            time.sleep(1)
    print(bid)
