"""Exercise the same loopback bundle in unprivileged Qt or WebKitGTK shells."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

# No IPC bridge. Host code only queries the fixed, local experiment.
probe = """JSON.stringify((()=>{
  if(!document.body?.dataset.ready) return null
  const v=window.lab.view
  const result={readyMs:performance.now(),stats:v.stats,driver:document.getElementById("driver").textContent,
    jspi:typeof WebAssembly.Suspending,stream:typeof DecompressionStream}
  if(v.scene && !v.lost) {
    if(!window.timing){
      window.timing={readyMs:result.readyMs}
      ;(async()=>{
        const frames=[],picks=[]
        function stats(samples) {
          const s=samples.slice().sort((x,y)=>x-y)
          return {p50:s[Math.ceil(s.length*.5)-1],p95:s[Math.ceil(s.length*.95)-1],samples}
        }
        for(let i=0;i<30;i++){
          const id=v.scene.contacts[i%3]
          v.renderer.setWorldPoint(...v.scene.centers[id],1)
          v.renderer.worldToDisplay()
          const [x,y]=v.renderer.getDisplayPoint()
          const t=performance.now()
          const hit=v.pick(x/devicePixelRatio,(v.stats.viewport[1]-y)/devicePixelRatio)
          if(hit?.face!==id) throw Error('Incorrect contact')
          picks.push(performance.now()-t)
        }
        await frame()
        let last=performance.now()
        for(let i=0;i<40;i++){
          v.camera.azimuth(i<20?1:-1)
          await v.draw()
          axes()
          await frame()
          const t=performance.now()
          frames.push(t-last)
          last=t
        }
        Object.assign(window.timing,{pickMs:stats(picks),frameMs:stats(frames),done:true})
      })().catch(e=>Object.assign(window.timing,{failure:String(e),done:true}))
    }
    if(!window.timing.done) return null
    Object.assign(result,window.timing)
    v.renderer.setWorldPoint(...v.scene.centers[43],1)
    v.renderer.worldToDisplay()
    const [x,y]=v.renderer.getDisplayPoint()
    result.pick=v.pick(x/devicePixelRatio,(v.stats.viewport[1]-y)/devicePixelRatio)
  }
  return result
})())"""


def qt(url, inspect=False):
    from PySide6 import __version__
    from PySide6.QtCore import QUrl, QTimer
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, qWebEngineChromiumVersion
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication, QFileDialog

    app = QApplication([])
    profile = QWebEngineProfile()
    web = QWebEngineView()
    web.setPage(QWebEnginePage(profile, web))
    results.update(version=__version__, chromium=qWebEngineChromiumVersion())

    def capture():
        web.grab().save(str(out / "qt.png"))
        app.quit()

    def received(value):
        if value and value != "null":
            results.update(json.loads(value))
            QTimer.singleShot(600, capture)
        else:
            QTimer.singleShot(200, poll)

    def poll():
        web.page().runJavaScript(probe, received)

    def save_draft(request):
        if request.url().scheme() != "blob" or request.mimeType() != "application/json":
            request.cancel()
            return
        name, _ = QFileDialog.getSaveFileName(web, "Save local draft", request.suggestedFileName(), "JSON (*.json)")
        if not name:
            request.cancel()
            return
        target = Path(name)
        request.setDownloadDirectory(str(target.parent))
        request.setDownloadFileName(target.name)
        request.accept()

    web.resize(1440, 940)
    web.load(QUrl(url))
    web.show()
    if inspect:
        profile.downloadRequested.connect(save_draft)
    else:
        QTimer.singleShot(45000, app.quit)
        QTimer.singleShot(300, poll)
    app.exec()
    web.close()
    from shiboken6 import delete
    delete(web)


def gtk(url):
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("WebKit2", "4.1")
    from gi.repository import Gtk, WebKit2, GLib

    results.update(version=".".join(str(f()) for f in (
        WebKit2.get_major_version, WebKit2.get_minor_version, WebKit2.get_micro_version)))
    window = Gtk.Window()
    window.set_default_size(1440, 940)
    web = WebKit2.WebView.new_with_context(WebKit2.WebContext.new_ephemeral())
    window.add(web)

    def capture(view, result):
        view.get_snapshot_finish(result).write_to_png(str(out / "webkit.png"))
        Gtk.main_quit()

    def received(view, result):
        try:
            value = view.evaluate_javascript_finish(result).to_string()
            if value and value != "null":
                results.update(json.loads(value))
                web.get_snapshot(WebKit2.SnapshotRegion.VISIBLE, WebKit2.SnapshotOptions.NONE, None, capture)
                return
        except GLib.Error:
            pass
        GLib.timeout_add(250, poll)

    def poll():
        web.evaluate_javascript(probe, -1, None, None, None, received)

    window.show_all()
    web.load_uri(url)
    GLib.timeout_add_seconds(45, Gtk.main_quit)
    GLib.timeout_add(300, poll)
    Gtk.main()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab")
    parser.add_argument("dest", type=Path)
    parser.add_argument("name", choices=["qt", "webkit"])
    parser.add_argument("--inspect", action="store_true", help="Open interactive Qt preview until closed")
    parser.add_argument("--assist", action="store_true", help="Enable the scripted UX test in that preview")
    args = parser.parse_args()
    if (args.inspect and args.name != "qt") or (args.assist and not args.inspect):
        parser.error("Preview requires qt --inspect")
    lab, dest, name = args.lab, args.dest, args.name
    results = {"host": name}
    out = Path(dest)
    if not args.inspect:
        out.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen([sys.executable, str(Path(__file__).with_name("serve.py")), lab], stdout=subprocess.PIPE, text=True) as server:
        try:
            address = server.stdout.readline().strip()
            if not address.startswith("http://127.0.0.1:"):
                raise RuntimeError("No local service")
            if args.inspect:
                qt(address + ("?assist" if args.assist else ""), inspect=True)
                sys.exit(0)
            start = time.monotonic()
            {"qt": qt, "webkit": gtk}[name](address + "?measure")
            results["hostSecondsThroughClose"] = time.monotonic() - start
            print(json.dumps(results, indent=2))
            (out / (name+".json")).write_text(json.dumps(results, indent=2)+"\n")
        finally:
            server.terminate()
