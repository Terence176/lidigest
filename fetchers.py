"""CAPTCHA-free academic paper fetchers: RSS/Atom, OpenAlex API, and Crossref API."""

from __future__ import annotations

import html
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import feedparser
import httpx

from config import beijing_now

USER_AGENT = "LithiumPaperRadar/1.0 (Local Research Aggregator; mailto:research@localhost)"


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    positions: list[tuple[int, str]] = []
    for word, idxs in inverted_index.items():
        if not isinstance(idxs, list):
            continue
        for idx in idxs:
            positions.append((idx, word))
    if not positions:
        return ""
    positions.sort(key=lambda item: item[0])
    return " ".join(word for _, word in positions).strip()


def parse_keywords(raw: str) -> list[str]:
    parts = re.split(r"[,;\n，；]+", raw or "")
    return [p.strip().lower() for p in parts if p.strip()]


def score_relevance(
    title: str,
    abstract: str,
    include_keywords: list[str],
    exclude_keywords: list[str],
    topics: list[dict[str, Any]] | None = None,
) -> tuple[int, list[str], list[str], bool]:
    """Return (score, matched_keywords, matched_topic_names, excluded)."""
    title_l = (title or "").lower()
    abs_l = (abstract or "").lower()
    combined = f"{title_l} {abs_l}"

    for ex in exclude_keywords:
        if ex and ex in combined:
            return 0, [], [], True

    score = 0
    matched: list[str] = []
    for kw in include_keywords:
        if not kw:
            continue
        in_title = kw in title_l
        in_abs = kw in abs_l
        if in_title or in_abs:
            matched.append(kw)
            score += 3 if in_title else 1

    matched_topics: list[str] = []
    if topics and score > 0:
        for t in topics:
            if not t.get("enabled", 1):
                continue
            t_kws = parse_keywords(t.get("keywords", ""))
            t_hit = False
            for tkw in t_kws:
                if not tkw:
                    continue
                in_t = tkw in title_l
                in_a = tkw in abs_l
                if in_t or in_a:
                    t_hit = True
                    score += 5 if in_t else 2
                    if tkw not in matched:
                        matched.append(tkw)
            if t_hit:
                matched_topics.append(t["name"])

    return score, matched[:10], matched_topics, False


def parse_date_str(entry: Any) -> str:
    for key in ("published_parsed", "updated_parsed"):
        parsed = entry.get(key)
        if parsed:
            try:
                return datetime(*parsed[:6], tzinfo=timezone.utc).strftime("%Y-%m-%d")
            except Exception:
                pass
    for key in ("published", "updated", "dc_date"):
        val = entry.get(key)
        if isinstance(val, str) and len(val) >= 10:
            m = re.search(r"\d{4}-\d{2}-\d{2}", val)
            if m:
                return m.group(0)
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def extract_doi_from_text(text: str) -> str:
    if not text:
        return ""
    m = re.search(r"(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)", text)
    if m:
        return m.group(1).rstrip(".,;)")
    return ""


async def fetch_rss(
    client: httpx.AsyncClient, source: dict[str, Any], max_items: int
) -> list[dict[str, Any]]:
    url = (source.get("url") or "").strip()
    if not url:
        return []

    resp = await client.get(url, follow_redirects=True)
    resp.raise_for_status()
    feed = feedparser.parse(resp.text)

    feed_title = strip_html(feed.feed.get("title", "")) or source["name"]
    results: list[dict[str, Any]] = []

    for entry in feed.entries[:max_items]:
        title = strip_html(entry.get("title", ""))
        if not title:
            continue
        link = entry.get("link", "") or ""
        abstract = strip_html(
            entry.get("summary", "")
            or entry.get("description", "")
            or (entry.get("content", [{}])[0].get("value", "") if entry.get("content") else "")
        )
        authors_list = []
        if entry.get("authors"):
            authors_list = [a.get("name", "").strip() for a in entry.get("authors", []) if a.get("name")]
        elif entry.get("author"):
            authors_list = [entry.get("author", "").strip()]

        doi = (
            entry.get("prism_doi")
            or entry.get("dc_identifier")
            or extract_doi_from_text(link)
            or extract_doi_from_text(abstract)
            or ""
        )
        doi = re.sub(r"^doi:\s*", "", str(doi), flags=re.IGNORECASE).strip()

        oa_pdf = ""
        if "arxiv.org/abs/" in link:
            oa_pdf = link.replace("/abs/", "/pdf/") + ".pdf"

        results.append(
            {
                "source_id": source["id"],
                "journal": source["name"].replace(" (RSS)", "").strip() or feed_title,
                "title": title,
                "authors": ", ".join(authors_list[:8]),
                "published_date": parse_date_str(entry),
                "doi": doi,
                "url": link or (f"https://doi.org/{doi}" if doi else ""),
                "oa_pdf_url": oa_pdf,
                "abstract": abstract,
            }
        )
    return results


async def fetch_openalex(
    client: httpx.AsyncClient,
    source: dict[str, Any],
    settings: dict[str, str],
    max_items: int,
) -> list[dict[str, Any]]:
    lookback_days = max(1, min(365, int(settings.get("lookback_days", "3") or 3)))
    from_date = (beijing_now() - timedelta(days=lookback_days)).strftime("%Y-%m-%d")

    filters = [f"from_publication_date:{from_date}"]
    issn = (source.get("issn") or "").strip()
    source_type = source.get("source_type", "openalex")

    if source_type == "openalex" and issn:
        filters.append(f"primary_location.source.issn:{issn}")

    params: dict[str, Any] = {
        "filter": ",".join(filters),
        "sort": "publication_date:desc",
        "per-page": min(50, max_items),
        "select": (
            "id,doi,title,publication_date,authorships,primary_location,"
            "best_oa_location,abstract_inverted_index"
        ),
    }

    query = (settings.get("openalex_query") or "lithium battery").strip()
    if source_type == "openalex_global" or source.get("require_keyword_match"):
        params["search"] = query

    resp = await client.get("https://api.openalex.org/works", params=params)
    resp.raise_for_status()
    data = resp.json()

    results: list[dict[str, Any]] = []
    for work in data.get("results", []):
        title = strip_html(work.get("title") or "")
        if not title:
            continue

        primary_loc = work.get("primary_location") or {}
        src_meta = primary_loc.get("source") or {}
        journal_name = (
            src_meta.get("display_name")
            or source["name"].replace(" (OpenAlex)", "").strip()
        )

        authorships = work.get("authorships") or []
        authors = [
            (a.get("author") or {}).get("display_name", "").strip()
            for a in authorships[:8]
            if (a.get("author") or {}).get("display_name")
        ]

        doi_raw = work.get("doi") or ""
        doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi_raw).strip()
        landing = primary_loc.get("landing_page_url") or doi_raw or work.get("id") or ""

        best_oa = work.get("best_oa_location") or {}
        oa_pdf = best_oa.get("pdf_url") or primary_loc.get("pdf_url") or ""

        abstract = reconstruct_openalex_abstract(work.get("abstract_inverted_index"))

        results.append(
            {
                "source_id": source["id"],
                "journal": journal_name,
                "title": title,
                "authors": ", ".join(authors),
                "published_date": work.get("publication_date") or "",
                "doi": doi,
                "url": landing,
                "oa_pdf_url": oa_pdf,
                "abstract": abstract,
            }
        )
    return results


async def fetch_crossref(
    client: httpx.AsyncClient,
    source: dict[str, Any],
    settings: dict[str, str],
    max_items: int,
) -> list[dict[str, Any]]:
    issn = (source.get("issn") or "").strip()
    lookback_days = max(1, min(365, int(settings.get("lookback_days", "3") or 3)))
    from_date = (beijing_now() - timedelta(days=lookback_days)).strftime("%Y-%m-%d")

    url = (
        f"https://api.crossref.org/journals/{issn}/works"
        if issn
        else "https://api.crossref.org/works"
    )
    params: dict[str, Any] = {
        "filter": f"from-pub-date:{from_date}",
        "sort": "published",
        "order": "desc",
        "rows": min(40, max_items),
    }
    if source.get("require_keyword_match"):
        params["query"] = (settings.get("openalex_query") or "lithium battery").strip()

    resp = await client.get(url, params=params)
    resp.raise_for_status()
    items = (resp.json().get("message") or {}).get("items", [])

    results: list[dict[str, Any]] = []
    for item in items:
        titles = item.get("title") or []
        title = strip_html(titles[0]) if titles else ""
        if not title:
            continue

        containers = item.get("container-title") or []
        journal_name = (
            strip_html(containers[0])
            if containers
            else source["name"].replace(" (Crossref)", "").strip()
        )

        authors = []
        for a in (item.get("author") or [])[:8]:
            name = f"{a.get('given', '')} {a.get('family', '')}".strip()
            if name:
                authors.append(name)

        date_parts = (
            (item.get("published-online") or {}).get("date-parts")
            or (item.get("published-print") or {}).get("date-parts")
            or (item.get("created") or {}).get("date-parts")
            or [[]]
        )
        dp = date_parts[0] if date_parts else []
        if len(dp) >= 3:
            pub_date = f"{dp[0]:04d}-{dp[1]:02d}-{dp[2]:02d}"
        elif len(dp) == 2:
            pub_date = f"{dp[0]:04d}-{dp[1]:02d}-01"
        elif len(dp) == 1:
            pub_date = f"{dp[0]:04d}-01-01"
        else:
            pub_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        doi = (item.get("DOI") or "").strip()
        link = item.get("URL") or (f"https://doi.org/{doi}" if doi else "")
        abstract = strip_html(item.get("abstract") or "")

        results.append(
            {
                "source_id": source["id"],
                "journal": journal_name,
                "title": title,
                "authors": ", ".join(authors),
                "published_date": pub_date,
                "doi": doi,
                "url": link,
                "oa_pdf_url": "",
                "abstract": abstract,
            }
        )
    return results


async def sync_source(
    client: httpx.AsyncClient,
    source: dict[str, Any],
    settings: dict[str, str],
    topics: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], int, str]:
    """Fetch and filter papers for one source.

    Returns (accepted_papers, total_scanned, status_message).
    """
    max_items = max(5, min(60, int(settings.get("max_per_source", "15") or 15)))
    source_type = source.get("source_type", "rss")

    if source_type == "rss":
        raw_items = await fetch_rss(client, source, max_items)
    elif source_type in ("openalex", "openalex_global"):
        raw_items = await fetch_openalex(client, source, settings, max_items)
    elif source_type == "crossref":
        raw_items = await fetch_crossref(client, source, settings, max_items)
    else:
        return [], 0, f"不支持的源类型: {source_type}"

    include_kws = parse_keywords(settings.get("include_keywords", ""))
    exclude_kws = parse_keywords(settings.get("exclude_keywords", ""))
    require_match = bool(source.get("require_keyword_match", 1))

    accepted: list[dict[str, Any]] = []
    for paper in raw_items:
        score, matched, matched_topics, excluded = score_relevance(
            paper.get("title", ""),
            paper.get("abstract", ""),
            include_kws,
            exclude_kws,
            topics=topics,
        )
        if excluded:
            continue
        if require_match and score == 0:
            continue
        paper["relevance_score"] = score
        paper["matched_keywords"] = ", ".join(matched)
        paper["matched_topics"] = ", ".join(matched_topics)
        accepted.append(paper)

    return accepted, len(raw_items), f"扫描 {len(raw_items)} 篇，匹配 {len(accepted)} 篇"
