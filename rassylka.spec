# PyInstaller spec: `pyinstaller rassylka.spec` → dist/Rassylka/ (Windows: Rassylka.exe)
import sys
from pathlib import Path

root = Path(SPECPATH)
pkg = root / "rassylka"

datas = [
    (str(pkg / "ui" / "qml"), "rassylka/ui/qml"),
    (str(pkg / "assets"), "rassylka/assets"),
]

excludes = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick", "PySide6.QtWebView",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtGraphs", "PySide6.QtMultimedia", "PySide6.QtPdf", "PySide6.QtLocation", "PySide6.QtPositioning",
    "PySide6.QtSensors", "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtSerialPort", "PySide6.QtSql",
    "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtQuick3D", "PySide6.QtVirtualKeyboard",
    "tkinter", "pytest",
]

a = Analysis(
    [str(root / "run.py")],
    pathex=[str(root)],
    datas=datas,
    hiddenimports=["qasync", "qrcode.image.pil", "PySide6.QtQuickControls2", "PySide6.QtSvg"],
    excludes=excludes,
    noarchive=False,
)

# The QML hook bundles every Qt module; the app only imports QtQuick, Controls (Basic), Layouts,
# Effects, Shapes and Dialogs, so the rest is dropped (≈ −300 MB).
DROP = (
    "3D", "Charts", "DataVisualization", "Graphs", "Location", "Multimedia", "Pdf", "Positioning",
    "Quick3D", "RemoteObjects", "Scxml", "Sensors", "SpatialAudio", "StateMachine", "QuickTest", "Qt6Test",
    "TextToSpeech", "VirtualKeyboard", "WebEngine", "WebChannel", "WebSockets", "WebView",
    "WaylandCompositor", "Qt6Sql", "StyleKit", "Material", "Universal", "Fusion", "Imagine", "FluentWinUI3",
    "QuickParticles", "QuickTimeline", "ShaderTools", "Qt5Compat", "QmlXmlListModel", "QmlLocalStorage",
    "LabsWavefrontMesh", "LabsSharedImage", "LabsAnimation", "Synchronizer", "DesignSupport", "DesignHelpers",
    "VectorImageGenerator",
)
DROP_DIRS = (
    "qml/Qt3D", "qml/Qt5Compat", "qml/QtCharts", "qml/QtDataVisualization", "qml/QtGraphs", "qml/QtLocation",
    "qml/QtMultimedia", "qml/QtPositioning", "qml/QtQuick3D", "qml/QtRemoteObjects", "qml/QtScxml",
    "qml/QtSensors", "qml/QtTest", "qml/QtTextToSpeech", "qml/QtWebChannel", "qml/QtWebEngine",
    "qml/QtWebSockets", "qml/QtWebView", "qml/QtQuick/Particles", "qml/QtQuick/Pdf", "qml/QtQuick/Scene2D",
    "qml/QtQuick/Scene3D", "qml/QtQuick/Timeline", "qml/QtQuick/VirtualKeyboard", "qml/QtQuick/LocalStorage",
    "plugins/sqldrivers", "plugins/multimedia", "plugins/position", "plugins/sensors", "plugins/webview",
    "plugins/texttospeech", "plugins/renderers", "plugins/geoservices", "plugins/sceneparsers",
    "plugins/assetimporters", "plugins/canbus", "plugins/designer", "plugins/qmltooling",
)


def keep(entry):
    name = entry[0].replace("\\", "/")
    base = name.rsplit("/", 1)[-1]
    if any(d in name for d in DROP_DIRS):
        return False
    if (base.startswith(("libQt6", "Qt6")) or "/qml/" in name) and any(k in base for k in DROP):
        return False
    return True


a.binaries = [e for e in a.binaries if keep(e)]
a.datas = [e for e in a.datas if keep(e)]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Rassylka",
    console=False,
    icon=str(pkg / "assets" / ("icon.ico" if sys.platform == "win32" else "icon.png")),
)
coll = COLLECT(exe, a.binaries, a.datas, name="Rassylka")
