from abc import ABC, abstractmethod
from dataclasses import dataclass
import os
import re
import sys
import arxiv
import feedparser
import requests

DEFAULT_USER_AGENT = "arxiv-issue-bot/1.0 (https://github.com/yzy1851169/arxiv-issue-bot)"
ARXIV_RSS_URL = "https://rss.arxiv.org/rss/{category}"


def _get_user_agent() -> str:
    ua = os.environ.get("ARXIV_USER_AGENT", "").strip()
    if ua and ua.isascii():
        return ua
    return DEFAULT_USER_AGENT


@dataclass
class Paper:
    source_id: str
    title: str
    authors: list[str]
    abstract: str
    url: str
    pdf_url: str | None
    categories: list[str]
    primary_category: str
    published: str
    updated: str = ""
    comment: str | None = None


class PaperFetcher(ABC):
    @abstractmethod
    def fetch(self, category: str, max_results: int) -> list[Paper]:
        ...


def _parse_rss_entry(entry: dict, fallback_category: str) -> Paper | None:
    raw_id = str(entry.get("id", ""))
    source_id = ""
    if "oai:arXiv.org:" in raw_id:
        source_id = raw_id.split("oai:arXiv.org:", 1)[1].strip()
    if not source_id:
        link = str(entry.get("link", ""))
        m = re.search(r"/abs/([^\s?#]+)", link)
        if m:
            source_id = m.group(1)
    if not source_id:
        return None

    summary = str(entry.get("summary", ""))
    abstract = re.sub(
        r"^arXiv:\S+\s+Announce Type:\s*\S+\s*Abstract:\s*",
        "",
        summary,
        flags=re.IGNORECASE | re.DOTALL,
    ).strip()

    author_str = str(entry.get("author", ""))
    authors = [a.strip() for a in author_str.split(",") if a.strip()]

    tags = entry.get("tags") or []
    categories = [str(t.get("term", "")).strip() for t in tags if t.get("term")]
    primary_category = categories[0] if categories else fallback_category

    published_parsed = entry.get("published_parsed")
    if published_parsed and len(published_parsed) >= 3:
        date_str = f"{published_parsed[0]:04d}-{published_parsed[1]:02d}-{published_parsed[2]:02d}"
    else:
        date_str = ""

    return Paper(
        source_id=source_id,
        title=str(entry.get("title", "")).strip(),
        authors=authors,
        abstract=abstract,
        url=f"https://arxiv.org/abs/{source_id}",
        pdf_url=f"https://arxiv.org/pdf/{source_id}",
        categories=categories or [fallback_category],
        primary_category=primary_category,
        published=date_str,
        updated=date_str,
        comment=None,
    )


def _parse_arxiv_result(result) -> Paper:
    updated_dt = getattr(result, "updated", None)
    updated_str = (
        updated_dt.strftime("%Y-%m-%d")
        if hasattr(updated_dt, "strftime")
        else ""
    )
    raw_comment = getattr(result, "comment", None)
    comment_str = raw_comment if isinstance(raw_comment, str) else None
    return Paper(
        source_id=result.get_short_id(),
        title=result.title,
        authors=[a.name for a in result.authors],
        abstract=result.summary,
        url=result.entry_id,
        pdf_url=result.pdf_url,
        categories=result.categories,
        primary_category=result.primary_category,
        published=result.published.strftime("%Y-%m-%d"),
        updated=updated_str,
        comment=comment_str,
    )


class ArxivFetcher(PaperFetcher):
    def __init__(self) -> None:
        self.user_agent = _get_user_agent()
        self.client = arxiv.Client()

    def _fetch_via_rss(self, category: str, max_results: int) -> list[Paper]:
        url = ARXIV_RSS_URL.format(category=category)
        resp = requests.get(url, headers={"User-Agent": self.user_agent}, timeout=30)
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
        papers: list[Paper] = []
        for entry in feed.entries[:max_results]:
            paper = _parse_rss_entry(entry, category)
            if paper is not None:
                papers.append(paper)
        return papers

    def fetch(self, category: str, max_results: int) -> list[Paper]:
        search = arxiv.Search(
            query=f"cat:{category}",
            max_results=max_results,
            sort_by=arxiv.SortCriterion.LastUpdatedDate,
            sort_order=arxiv.SortOrder.Descending,
        )
        papers: list[Paper] = []
        try:
            for result in self.client.results(search):
                papers.append(_parse_arxiv_result(result))
            return papers
        except (arxiv.HTTPError, requests.RequestException) as exc:
            print(
                f"WARNING: arXiv API failed for {category} ({exc}); "
                f"falling back to RSS feed",
                file=sys.stderr,
            )
            return self._fetch_via_rss(category, max_results)

    def fetch_by_ids(self, arxiv_ids: list[str]) -> list[Paper]:
        if not arxiv_ids:
            return []
        search = arxiv.Search(
            query="",
            id_list=arxiv_ids,
            max_results=max(len(arxiv_ids), 10),
        )
        try:
            return [
                _parse_arxiv_result(result)
                for result in self.client.results(search)
            ]
        except (arxiv.HTTPError, requests.RequestException) as exc:
            print(
                f"WARNING: arXiv API failed for id_list {arxiv_ids} ({exc}); "
                f"skipping backfill",
                file=sys.stderr,
            )
            return []
