"""What the planner and the chat adviser are given, read from the files in prompts/:
where their instructions live, the adviser's tools and the trusted sites.
"""

from __future__ import annotations

from urllib.parse import urlparse

import yaml

from app.config import REPO_ROOT
from app.rules import load_loan_rules

PROMPTS_DIR = REPO_ROOT / "prompts"

# Tools the chat adviser gets: everything except web research.
ADVISOR_TOOLS = (
    "get_plan",
    "get_benchmarks",
    "update_assumptions",
    "compare_tax_regimes",
    "what_if_loan",
    "market_snapshot",
    "save_section",
)


def _read(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8").strip()


def trusted_sites() -> list[str]:
    """Hosts the planner may search and read: the listed ones plus the banks' own sites."""
    tiers = yaml.safe_load(_read("trusted_sites.yaml"))
    sites = [site for tier in tiers.values() for site in tier]
    for product in load_loan_rules().products:
        host = urlparse(product.source_url or "").hostname
        if host:
            sites.append(host.removeprefix("www."))
    # A listed domain covers its subdomains, so drop any that another entry covers.
    unique = sorted(set(sites))
    return [s for s in unique if not any(s.endswith("." + other) for other in unique)]
