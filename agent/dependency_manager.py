"""
Dependency Manager — Auto-detect and install required packages.

Uses AST-based import analysis to detect required third-party packages,
checks if they're installed, and installs missing ones via pip.
"""

import ast
import subprocess
import sys


# Standard library modules (Python 3.12) — won't try to install these
STDLIB_MODULES = frozenset({
    'abc', 'aifc', 'argparse', 'array', 'ast', 'asynchat', 'asyncio',
    'asyncore', 'atexit', 'base64', 'bdb', 'binascii', 'binhex',
    'bisect', 'builtins', 'bz2', 'calendar', 'cgi', 'cgitb', 'chunk',
    'cmath', 'cmd', 'code', 'codecs', 'codeop', 'collections',
    'colorsys', 'compileall', 'concurrent', 'configparser', 'contextlib',
    'contextvars', 'copy', 'copyreg', 'cProfile', 'crypt', 'csv',
    'ctypes', 'curses', 'dataclasses', 'datetime', 'dbm', 'decimal',
    'difflib', 'dis', 'distutils', 'doctest', 'email', 'encodings',
    'enum', 'errno', 'faulthandler', 'fcntl', 'filecmp', 'fileinput',
    'fnmatch', 'fractions', 'ftplib', 'functools', 'gc', 'getopt',
    'getpass', 'gettext', 'glob', 'grp', 'gzip', 'hashlib', 'heapq',
    'hmac', 'html', 'http', 'idlelib', 'imaplib', 'imghdr', 'imp',
    'importlib', 'inspect', 'io', 'ipaddress', 'itertools', 'json',
    'keyword', 'lib2to3', 'linecache', 'locale', 'logging', 'lzma',
    'mailbox', 'mailcap', 'marshal', 'math', 'mimetypes', 'mmap',
    'modulefinder', 'multiprocessing', 'netrc', 'nis', 'nntplib',
    'numbers', 'operator', 'optparse', 'os', 'ossaudiodev', 'pathlib',
    'pdb', 'pickle', 'pickletools', 'pipes', 'pkgutil', 'platform',
    'plistlib', 'poplib', 'posix', 'posixpath', 'pprint', 'profile',
    'pstats', 'pty', 'pwd', 'py_compile', 'pyclbr', 'pydoc',
    'queue', 'quopri', 'random', 're', 'readline', 'reprlib',
    'resource', 'rlcompleter', 'runpy', 'sched', 'secrets', 'select',
    'selectors', 'shelve', 'shlex', 'shutil', 'signal', 'site',
    'smtpd', 'smtplib', 'sndhdr', 'socket', 'socketserver', 'sqlite3',
    'ssl', 'stat', 'statistics', 'string', 'stringprep', 'struct',
    'subprocess', 'sunau', 'symtable', 'sys', 'sysconfig', 'syslog',
    'tabnanny', 'tarfile', 'telnetlib', 'tempfile', 'termios', 'test',
    'textwrap', 'threading', 'time', 'timeit', 'tkinter', 'token',
    'tokenize', 'tomllib', 'trace', 'traceback', 'tracemalloc',
    'tty', 'turtle', 'turtledemo', 'types', 'typing', 'unicodedata',
    'unittest', 'urllib', 'uu', 'uuid', 'venv', 'warnings', 'wave',
    'weakref', 'webbrowser', 'winreg', 'winsound', 'wsgiref',
    'xdrlib', 'xml', 'xmlrpc', 'zipapp', 'zipfile', 'zipimport', 'zlib',
    '_thread', '__future__',
})

# Common PyPI package name != import name mappings
IMPORT_TO_PACKAGE = {
    'cv2': 'opencv-python',
    'PIL': 'Pillow',
    'sklearn': 'scikit-learn',
    'skimage': 'scikit-image',
    'bs4': 'beautifulsoup4',
    'yaml': 'pyyaml',
    'attr': 'attrs',
    'dotenv': 'python-dotenv',
    'gi': 'PyGObject',
    'wx': 'wxPython',
    'serial': 'pyserial',
    'usb': 'pyusb',
    'Crypto': 'pycryptodome',
    'jwt': 'PyJWT',
    'docx': 'python-docx',
    'pptx': 'python-pptx',
    'xlrd': 'xlrd',
    'openpyxl': 'openpyxl',
}


def detect_imports(code):
    """
    Parse Python code and extract all top-level import module names.

    Returns a set of base module names (e.g., {'flask', 'requests', 'numpy'}).
    """
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return set()

    imports = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split('.')[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.add(node.module.split('.')[0])

    return imports


def get_third_party_imports(code):
    """
    Detect imports that are NOT in the standard library.

    Returns a set of third-party module names.
    """
    all_imports = detect_imports(code)
    return all_imports - STDLIB_MODULES


def is_package_installed(package_name):
    """Check if a Python package is importable."""
    try:
        result = subprocess.run(
            [sys.executable, "-c", f"import {package_name}"],
            capture_output=True, text=True, timeout=10
        )
        return result.returncode == 0
    except Exception:
        return False


def install_package(package_name):
    """Install a package using pip. Returns (success, message)."""
    pip_name = IMPORT_TO_PACKAGE.get(package_name, package_name)
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", pip_name],
            capture_output=True, text=True, timeout=120
        )
        if result.returncode == 0:
            return True, f"✅ Installed: {pip_name}"
        else:
            return False, f"❌ Failed to install {pip_name}: {result.stderr[:200]}"
    except subprocess.TimeoutExpired:
        return False, f"⏱️ Timeout installing {pip_name}"
    except Exception as e:
        return False, f"❌ Error installing {pip_name}: {e}"


def auto_install_dependencies(code, verbose=True):
    """
    Detect and install all missing third-party dependencies in generated code.

    Returns:
        (all_installed: bool, messages: list[str])
    """
    third_party = get_third_party_imports(code)
    messages = []
    all_ok = True

    if not third_party:
        return True, ["No third-party dependencies detected."]

    if verbose:
        print(f"\n📦 Detected dependencies: {', '.join(sorted(third_party))}")

    for module in sorted(third_party):
        if is_package_installed(module):
            msg = f"  ✓ {module} — already installed"
            messages.append(msg)
            if verbose:
                print(msg)
        else:
            if verbose:
                print(f"  ⬇️ Installing {module}...")
            success, msg = install_package(module)
            messages.append(msg)
            if verbose:
                print(f"  {msg}")
            if not success:
                all_ok = False

    return all_ok, messages
