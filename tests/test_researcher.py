"""Tests for agent.researcher module (with mocked HTTP)."""

from unittest.mock import patch, MagicMock
from agent.researcher import search_docs, _extract_text, _fetch_page_content


def test_extract_text_removes_scripts():
    """Verify script and style tags are stripped."""
    html = """
    <html>
    <head><script>alert('x')</script><style>body{color:red}</style></head>
    <body><p>Hello World</p></body>
    </html>
    """
    result = _extract_text(html)
    assert "Hello World" in result
    assert "alert" not in result
    assert "color:red" not in result


def test_extract_text_max_chars():
    """Verify text is truncated to max_chars."""
    html = "<html><body><p>" + "x" * 1000 + "</p></body></html>"
    result = _extract_text(html, max_chars=100)
    assert len(result) <= 100


@patch("agent.researcher.requests.get")
def test_search_docs_success(mock_get):
    """Verify search returns formatted results on success."""
    mock_response = MagicMock()
    mock_response.text = """
    <html><body>
    <a class="result__a" href="https://example.com">Example Title</a>
    </body></html>
    """
    mock_response.raise_for_status = MagicMock()
    mock_get.return_value = mock_response

    result = search_docs("test query")
    assert isinstance(result, str)


@patch("agent.researcher.requests.get")
def test_search_docs_connection_error(mock_get):
    """Verify graceful handling when search fails."""
    mock_get.side_effect = Exception("Connection refused")

    result = search_docs("test query")
    assert "Error" in result or "No internet" in result
