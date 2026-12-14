import requests
from bs4 import BeautifulSoup
import re


def _extract_text(html, max_chars=500):
    """Extract readable text from HTML, removing scripts/styles."""
    soup = BeautifulSoup(html, "html.parser")

    # Remove script and style elements
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    text = soup.get_text(separator=" ", strip=True)
    # Collapse multiple whitespace
    text = re.sub(r'\s+', ' ', text)
    return text[:max_chars]


def _fetch_page_content(url, timeout=10):
    """Fetch and extract readable text from a URL."""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
        }
        res = requests.get(url, headers=headers, timeout=timeout)
        res.raise_for_status()
        return _extract_text(res.text)
    except Exception:
        return ""


def search_docs(query):
    """
    Search DuckDuckGo for the query, fetch top 3 result pages,
    and return their extracted content for LLM context.
    """
    try:
        search_url = f"https://duckduckgo.com/html/?q={query}"
        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
        }
        res = requests.get(search_url, headers=headers, timeout=10)

        soup = BeautifulSoup(res.text, "html.parser")

        results = []
        links_found = 0

        for a in soup.select("a.result__a"):
            if links_found >= 3:
                break

            title = a.get_text(strip=True)
            href = a.get("href", "")

            # DuckDuckGo wraps URLs — try to extract the real URL
            if "uddg=" in href:
                from urllib.parse import unquote, urlparse, parse_qs
                parsed = urlparse(href)
                params = parse_qs(parsed.query)
                href = unquote(params.get("uddg", [href])[0])

            if not href.startswith("http"):
                continue

            links_found += 1

            # Fetch the actual page content
            page_content = _fetch_page_content(href)

            if page_content:
                results.append(
                    f"📄 [{title}]\n"
                    f"   URL: {href}\n"
                    f"   Content: {page_content}\n"
                )
            else:
                results.append(f"📄 [{title}] (URL: {href}) — could not fetch content\n")

        if not results:
            return "No relevant search results found."

        return "\n".join(results)

    except Exception as e:
        return f"No internet results found (Error: {e})"
