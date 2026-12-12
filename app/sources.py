"""Thin clients for the official sources (and Tavily). No Streamlit imports: these run in worker threads."""

from __future__ import annotations

import os
from functools import lru_cache
from urllib.parse import urlencode

import requests

TIMEOUT = 15  # seconds per source (PRD F5.4)

# L&I contractor datasets on data.wa.gov (Socrata, no key needed)
LNI_GENERAL = "m8qx-ubtq"
LNI_BOND = "bzff-4fmt"
LNI_INSURANCE = "ciwg-agsx"
LNI_VERIFY_URL = "https://secure.lni.wa.gov/verify/"
CCFS_URL = "https://ccfs.sos.wa.gov/"


def dataset_page(dataset: str) -> str:
    return f"https://data.wa.gov/d/{dataset}"


def soql_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def socrata_url(dataset: str, where: str, order: str | None = None, limit: int = 20) -> str:
    params = {"$where": where, "$limit": limit}
    if order:
        params["$order"] = order
    return f"https://data.wa.gov/resource/{dataset}.json?" + urlencode(params)


@lru_cache(maxsize=256)
def get_json(url: str):
    r = requests.get(url, timeout=TIMEOUT, headers={"User-Agent": "shopfront-scout-demo"})
    if r.status_code == 404 and "api.fda.gov" in url:
        return {"results": []}  # openFDA returns 404 for "no matches"
    r.raise_for_status()
    return r.json()


def socrata(dataset: str, where: str, order: str | None = None, limit: int = 20) -> tuple[list[dict], str]:
    url = socrata_url(dataset, where, order, limit)
    return get_json(url), url


def openfda_recalls(firm: str, limit: int = 20) -> tuple[list[dict], str]:
    url = "https://api.fda.gov/food/enforcement.json?" + urlencode(
        {"search": f'recalling_firm:"{firm}"', "limit": limit, "sort": "report_date:desc"}
    )
    return get_json(url)["results"], url


def tavily_search(**kwargs) -> list[dict]:
    if not os.getenv("TAVILY_API_KEY"):
        raise RuntimeError("TAVILY_API_KEY is not set")
    from tavily import TavilyClient

    return TavilyClient().search(**kwargs).get("results", [])
