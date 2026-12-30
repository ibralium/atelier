#!/usr/bin/env python3
# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Fenêtre d'Atelier (Linux)."""
import os, subprocess, sys, threading
from PySide6.QtCore import QMarginsF, QObject, Signal, Qt, QEventLoop, QSettings, QStandardPaths, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QPageLayout, QPageSize
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QFileDialog
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import noyau as N, outils, serveur
class Pont(QObject):
    """ce que le serveur demande à la fenêtre, depuis un autre fil"""
    note = Signal(str, str); regle = Signal(dict); demande = Signal(object)
PAGE = QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait, QMarginsF(15, 15, 15, 15), QPageLayout.Unit.Millimeter)
class Page(QWebEnginePage):
    def acceptNavigationRequest(self, u, t, principal): return u.host() == "127.0.0.1" or u.scheme() in ("data", "blob", "about")
    def javaScriptConsoleMessage(self, n, m, l, s):
        if n == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel: print(f"{s.split('/')[-1]}:{l} {m}", file=sys.stderr)
class Causette(QWebEngineView):
    """la conversation sortie de l'app : une vraie fenêtre, à poser sur n'importe quel écran"""
    def __init__(self, profil, mere):
        super().__init__(); p = Page(profil, self); self.setPage(p); p.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True); self.mere = mere
        self.setWindowTitle("Claude"); self.resize(440, 640); self.setMinimumSize(320, 380); g = QSettings("Atelier", "fenetre").value("causette")
        if g: self.restoreGeometry(g)
        p.titleChanged.connect(lambda t: self.setWindowTitle(t or "Claude")); p.windowCloseRequested.connect(self.close)
    def contextMenuEvent(self, e): e.accept()
    def closeEvent(self, e):
        QSettings("Atelier", "fenetre").setValue("causette", self.saveGeometry()); self.mere.filles.discard(self); super().closeEvent(e); self.deleteLater()
class Fenetre(QWebEngineView):
    def __init__(self, url):
        super().__init__(); self.filles = set(); p = Page(QWebEngineProfile(self), self); self.setPage(p); s = p.settings()
        for a in ("JavascriptCanAccessClipboard", "WebGLEnabled", "JavascriptCanOpenWindows"): s.setAttribute(getattr(QWebEngineSettings.WebAttribute, a), True)
        self.setWindowTitle("Atelier"); self.resize(1440, 900); self.setMinimumSize(980, 640); g = QSettings("Atelier", "fenetre").value("geometrie")
        if g: self.restoreGeometry(g)
        self.printRequested.connect(self.pdf); p.pdfPrintingFinished.connect(lambda f, ok: QDesktopServices.openUrl(QUrl.fromLocalFile(f)) if ok else None); self.load(QUrl(url))
    def createWindow(self, t): f = Causette(self.page().profile(), self); self.filles.add(f); f.show(); return f
    def contextMenuEvent(self, e): e.accept()
    def pdf(self):
        d = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation); f, _ = QFileDialog.getSaveFileName(self, "Enregistrer le dossier", d+"/dossier.pdf", "PDF (*.pdf)")
        if f: self.page().printToPdf(f, PAGE)
    def regler(self, r):
        QApplication.styleHints().setColorScheme({"clair": Qt.ColorScheme.Light, "sombre": Qt.ColorScheme.Dark}.get(r.get("theme"), Qt.ColorScheme.Unknown)); self.setZoomFactor({"grand": 1.15, "tres": 1.3, "petit": .9}.get(r.get("texte"), 1))
    def noter(self, t, x):
        if self.isActiveWindow() or N.reglages().get("notifications") is False or not outils.ou("notify-send"): return
        outils.muet([outils.ou("notify-send"), "-a", "Atelier", "-i", N.ICI+"/ui/icone.svg", "--", t, x])
    def closeEvent(self, e):
        # attend l'enregistrement du dernier geste avant de fermer
        QSettings("Atelier", "fenetre").setValue("geometrie", self.saveGeometry()); b = QEventLoop(); self.page().runJavaScript("window.vider&&vider().then(()=>0);1", lambda r: QTimer.singleShot(250, b.quit)); QTimer.singleShot(2000, b.quit); b.exec(); [f.close() for f in list(self.filles)]; super().closeEvent(e)
def journal():
    """les erreurs restent dans un petit fichier, sur ce PC seulement"""
    import miseajour; f = miseajour.JOURNAL; os.makedirs(os.path.dirname(f), exist_ok=True)
    if os.path.exists(f) and os.path.getsize(f) > 400_000: os.replace(f, f+".ancien")
    if not sys.stderr or not sys.stderr.isatty(): h = open(f, "a", encoding="utf-8", buffering=1); sys.stderr = sys.stdout = h
def main():
    recu = next((os.path.realpath(x) for x in sys.argv[1:] if x.endswith(".atelier") and os.path.isfile(x)), ""); journal(); os.makedirs(N.RACINE, exist_ok=True); a = QApplication(sys.argv); a.setApplicationName("Atelier"); a.setDesktopFileName("atelier"); a.setWindowIcon(QIcon(N.ICI+"/ui/icone.svg"))
    # une seule fenêtre à la fois : deux copies s'écraseraient leurs dessins
    k = QLocalSocket(); k.connectToServer("atelier-unique")
    if k.waitForConnected(300): k.write(recu.encode()+b"\n"); k.waitForBytesWritten(500); return 0
    QLocalServer.removeServer("atelier-unique"); srv = QLocalServer(); srv.setSocketOptions(QLocalServer.SocketOption.UserAccessOption); srv.listen("atelier-unique")
    f = Fenetre("http://127.0.0.1:%d/?cle=%s" % (serveur.demarrer(), serveur.CLE)); f.show(); f.regler(N.reglages()); f.loadFinished.connect(lambda ok: f.regler(N.reglages()))
    p = Pont(); p.note.connect(f.noter); p.regle.connect(f.regler); p.demande.connect(lambda g: g()); outils.NOTIFIER.append(p.note.emit); serveur.SUR_REGLAGES.append(p.regle.emit)
    def demander(quoi):
        """ouvre une boîte de fichiers dans la fenêtre, et attend la réponse"""
        def g(*x):
            R, e = [], threading.Event(); p.demande.emit(lambda: (R.append(quoi(*x)), e.set())); e.wait(600); return R[0] if R else ""
        return g
    serveur.CHOISIR += [demander(lambda t, k: QFileDialog.getOpenFileName(f, t, os.path.expanduser("~"), k)[0]), demander(lambda t: QFileDialog.getExistingDirectory(f, t, N.RACINE))]
    def arrive(x):
        """un double-clic sur un fichier .atelier"""
        def g():
            try: i, m = serveur.partage.importer(x)["id"], ""
            except N.Erreur as z: i, m = "", str(z)
            import json; f.page().runJavaScript(f"window.atelier&&atelier.arrive({json.dumps(i)},{json.dumps(m)})")
        p.demande.emit(g)
    if recu: f.loadFinished.connect(lambda ok: QTimer.singleShot(900, lambda: arrive(recu)), Qt.ConnectionType.SingleShotConnection)
    def deuxieme():
        q = srv.nextPendingConnection(); f.setWindowState(f.windowState() & ~Qt.WindowState.WindowMinimized); f.raise_(); f.activateWindow(); q.waitForReadyRead(400); x = bytes(q.readAll()).decode(errors="replace").strip()
        if x.endswith(".atelier") and os.path.isfile(x): arrive(x)
    srv.newConnection.connect(deuxieme)
    c = a.exec()
    if serveur.agent.TRAVAUX:  # Claude ne continue pas sans l'application
        import time; serveur.agent.ATTENTE.clear(); serveur.agent.arreter(); t = time.time()
        while serveur.agent.TRAVAUX and time.time()-t < 4: time.sleep(.05)
    return c
if __name__ == "__main__": sys.exit(main())
