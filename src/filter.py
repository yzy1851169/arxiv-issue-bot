from src.fetcher import Paper


def filter_papers(
    papers: list[Paper],
    keywords: list[str],
    category_keywords: dict[str, list[str]] | None = None,
) -> list[Paper]:
    keywords_lower = [kw.lower() for kw in keywords]
    category_keywords_lower = {
        category: [kw.lower() for kw in kws]
        for category, kws in (category_keywords or {}).items()
    }
    if not keywords_lower and not category_keywords_lower:
        return papers
    result = []
    for p in papers:
        text = (p.title + "\n" + p.abstract).lower()
        if any(kw in text for kw in keywords_lower):
            result.append(p)
            continue
        extra_keywords = [
            kw
            for category in p.categories
            for kw in category_keywords_lower.get(category, [])
        ]
        if any(kw in text for kw in extra_keywords):
            result.append(p)
    return result
