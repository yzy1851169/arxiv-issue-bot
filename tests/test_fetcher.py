from unittest.mock import MagicMock, patch
from datetime import datetime

from src.fetcher import ArxivFetcher, Paper


def _mock_arxiv_result():
    result = MagicMock()
    result.get_short_id.return_value = "2401.12345v1"
    result.title = "Test Paper Title"
    result.authors = [MagicMock(name="Alice"), MagicMock(name="Bob")]
    result.authors[0].name = "Alice"
    result.authors[1].name = "Bob"
    result.summary = "This is the abstract."
    result.entry_id = "https://arxiv.org/abs/2401.12345v1"
    result.pdf_url = "https://arxiv.org/pdf/2401.12345v1"
    result.categories = ["cs.AI", "cs.LG"]
    result.primary_category = "cs.AI"
    result.published = datetime(2024, 1, 15)
    return result


@patch("src.fetcher.arxiv.Client")
def test_arxiv_fetcher_returns_papers(mock_client_cls):
    mock_client = MagicMock()
    mock_client_cls.return_value = mock_client
    mock_client.results.return_value = [_mock_arxiv_result()]

    fetcher = ArxivFetcher()
    papers = fetcher.fetch("cs.AI", max_results=10)

    assert len(papers) == 1
    p = papers[0]
    assert isinstance(p, Paper)
    assert p.source_id == "2401.12345v1"
    assert p.title == "Test Paper Title"
    assert p.authors == ["Alice", "Bob"]
    assert p.published == "2024-01-15"
    assert p.primary_category == "cs.AI"


@patch("src.fetcher.arxiv.Client")
def test_arxiv_fetcher_empty_results(mock_client_cls):
    mock_client = MagicMock()
    mock_client_cls.return_value = mock_client
    mock_client.results.return_value = []

    fetcher = ArxivFetcher()
    papers = fetcher.fetch("cs.AI", max_results=10)

    assert papers == []


@patch("src.fetcher.arxiv.Client")
def test_arxiv_fetcher_fetch_by_ids(mock_client_cls):
    mock_client = MagicMock()
    mock_client_cls.return_value = mock_client
    mock_client.results.return_value = [_mock_arxiv_result()]

    fetcher = ArxivFetcher()
    papers = fetcher.fetch_by_ids(["2401.12345", "2401.12346"])

    assert len(papers) == 1
    assert papers[0].source_id == "2401.12345v1"
    search = mock_client.results.call_args[0][0]
    assert search.id_list == ["2401.12345", "2401.12346"]


@patch("src.fetcher.arxiv.Client")
def test_arxiv_fetcher_fetch_by_ids_empty(mock_client_cls):
    fetcher = ArxivFetcher()

    assert fetcher.fetch_by_ids([]) == []
    mock_client_cls.return_value.results.assert_not_called()


@patch("src.fetcher.requests.get")
@patch("src.fetcher.arxiv.Client")
def test_arxiv_fetcher_falls_back_to_rss_on_403(mock_client_cls, mock_get):
    import arxiv

    mock_client = MagicMock()
    mock_client_cls.return_value = mock_client
    mock_client.results.side_effect = arxiv.HTTPError("https://export.arxiv.org/api/query", 3, 403)

    rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/">
      <channel>
        <item>
          <title>Fallback Paper Title</title>
          <link>https://arxiv.org/abs/2612.01084</link>
          <guid isPermaLink="false">oai:arXiv.org:2612.01084v1</guid>
          <description>arXiv:2612.01084v1 Announce Type: new
Abstract: This is the RSS abstract.</description>
          <dc:creator>Alice, Bob</dc:creator>
          <category>cs.AR</category>
          <category>cs.AI</category>
          <pubDate>Wed, 02 Dec 2026 00:00:00 -0500</pubDate>
        </item>
      </channel>
    </rss>"""
    mock_resp = MagicMock()
    mock_resp.content = rss_xml
    mock_get.return_value = mock_resp

    fetcher = ArxivFetcher()
    papers = fetcher.fetch("cs.AR", max_results=10)

    assert len(papers) == 1
    p = papers[0]
    assert p.source_id == "2612.01084v1"
    assert p.title == "Fallback Paper Title"
    assert p.authors == ["Alice", "Bob"]
    assert p.abstract == "This is the RSS abstract."
    assert p.primary_category == "cs.AR"
    assert p.categories == ["cs.AR", "cs.AI"]
    assert p.published == "2026-12-02"
