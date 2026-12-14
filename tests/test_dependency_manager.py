"""Tests for agent.dependency_manager module."""

from agent.dependency_manager import (
    detect_imports,
    get_third_party_imports,
    IMPORT_TO_PACKAGE,
)


def test_detect_imports_simple():
    """Verify basic import detection."""
    code = "import os\nimport json\nimport flask"
    result = detect_imports(code)
    assert "os" in result
    assert "json" in result
    assert "flask" in result


def test_detect_imports_from():
    """Verify 'from x import y' detection."""
    code = "from flask import Flask\nfrom os.path import join"
    result = detect_imports(code)
    assert "flask" in result
    assert "os" in result


def test_detect_imports_syntax_error():
    """Verify graceful handling of syntax errors."""
    code = "import def class("
    result = detect_imports(code)
    assert result == set()


def test_get_third_party_imports():
    """Verify stdlib modules are filtered out."""
    code = "import os\nimport json\nimport flask\nimport numpy"
    result = get_third_party_imports(code)
    assert "os" not in result
    assert "json" not in result
    assert "flask" in result
    assert "numpy" in result


def test_get_third_party_empty():
    """Verify no false positives with only stdlib imports."""
    code = "import os\nimport sys\nimport json\nimport math"
    result = get_third_party_imports(code)
    assert len(result) == 0


def test_import_to_package_mapping():
    """Verify known import→package mappings exist."""
    assert IMPORT_TO_PACKAGE["cv2"] == "opencv-python"
    assert IMPORT_TO_PACKAGE["PIL"] == "Pillow"
    assert IMPORT_TO_PACKAGE["sklearn"] == "scikit-learn"
    assert IMPORT_TO_PACKAGE["bs4"] == "beautifulsoup4"
    assert IMPORT_TO_PACKAGE["yaml"] == "pyyaml"
