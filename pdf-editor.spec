# -*- mode: python ; coding: utf-8 -*-

EXCLUDES = [
    # 排除未使用的龐大第三方套件（避免被 PyMuPDF 可選匯入拉入）
    'pandas', 'numpy', 'PIL', 'Pillow', 'lxml', 'matplotlib', 'scipy',
    'torch', 'cv2', 'qtawesome', 'qtpy', 'PySide6', 'shiboken6',
    'fontTools', 'fonttools', 'reportlab', 'pypdf', 'PyPDF2',
    'pdfplumber', 'pdfminer', 'cryptography', 'OpenSSL', 'requests',
    'aiohttp', 'flask', 'jinja2', 'werkzeug', 'openpyxl', 'docx',
    'pptx', 'playwright', 'whisper', 'mediapipe', 'onnxruntime',
    'numba', 'llvmlite', 'sympy', 'networkx', 'setuptools',
    'pkg_resources', 'distutils', 'pip', 'wheel',
    # 排除未使用的 Python 標準函式庫
    'tkinter', '_tkinter', 'unittest', 'pydoc', 'doctest',
    'email', 'http', 'urllib', 'xmlrpc', 'ftplib', 'smtplib',
    'imaplib', 'poplib', 'sqlite3', '_sqlite3', 'ssl', '_ssl',
    'bz2', 'lzma', 'multiprocessing', 'concurrent', 'asyncio',
    'curses', 'lib2to3',
    # 排除未使用的 PyQt6 模組
    'PyQt6.QtNetwork', 'PyQt6.QtOpenGL', 'PyQt6.QtOpenGLWidgets',
    'PyQt6.QtPdf', 'PyQt6.QtPdfWidgets', 'PyQt6.QtQml', 'PyQt6.QtQuick',
    'PyQt6.QtQuickWidgets', 'PyQt6.QtSql', 'PyQt6.QtSvgWidgets',
    'PyQt6.QtTest', 'PyQt6.QtXml', 'PyQt6.QtDBus', 'PyQt6.QtDesigner',
    'PyQt6.QtHelp', 'PyQt6.QtMultimedia', 'PyQt6.QtMultimediaWidgets',
    'PyQt6.QtPositioning', 'PyQt6.QtPrintSupport', 'PyQt6.QtRemoteObjects',
    'PyQt6.QtSensors', 'PyQt6.QtSerialPort', 'PyQt6.QtSpatialAudio',
    'PyQt6.QtStateMachine', 'PyQt6.QtTextToSpeech', 'PyQt6.QtWebChannel',
    'PyQt6.QtWebEngineCore', 'PyQt6.QtWebEngineWidgets', 'PyQt6.QtWebSockets',
    'PyQt6.QtBluetooth', 'PyQt6.QtNfc',
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('assets/fa6-solid.ttf', 'assets'),
        ('assets/fa6-regular.ttf', 'assets'),
        ('assets/fa6-brands.ttf', 'assets'),
    ],
    hiddenimports=[
        'styles',
        'locales',
        'items',
        'canvas',
        'commands',
        'properties_panel',
        'pdf_manager',
        'fa_icons',
        'widgets',
        'batch_dialogs',
        'PyQt6.QtSvg',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
    optimize=2,
)

# 過濾非必要的大型 Qt DLL、加密庫與多餘插件以極致縮減單檔 EXE 體積
DROP_BINARY_KEYWORDS = (
    'opengl32sw.dll',
    'd3dcompiler_',
    'qt6pdf.dll',
    'qt6network.dll',
    'qt6opengl.dll',
    'qt6quick',
    'qt6qml',
    'qt6sql',
    'qt6dbus',
    'qt6virtualkeyboard',
    'libcrypto-',
    'libssl-',
    'sqlite3.dll',
    'qpdf.dll',
    'qsvg.dll',
    'qsvgicon.dll',
    'qtiff.dll',
    'qwebp.dll',
    'qgif.dll',
    'qicns.dll',
    'qico.dll',
    'qjpeg.dll',
    'qtga.dll',
    'qwbmp.dll',
    'qdirect2d.dll',
    'qminimal.dll',
    'qoffscreen.dll',
    'qnetworklistmanager.dll',
    'qschannelbackend.dll',
    'qcertonlybackend.dll',
)

def _should_keep(entry_name: str) -> bool:
    low = entry_name.replace('\\', '/').lower()
    if '/translations/' in low or low.endswith('.qm'):
        return False
    for kw in DROP_BINARY_KEYWORDS:
        if kw in low:
            return False
    return True

a.binaries = [b for b in a.binaries if _should_keep(b[0])]
a.datas = [d for d in a.datas if _should_keep(d[0])]

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='pdf-editor',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
