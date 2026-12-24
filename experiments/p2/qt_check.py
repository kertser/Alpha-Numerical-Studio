"""Transitional Qt parity probe. Use isolated offline settings and a disposable directory."""
import json
import sys
import time
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from studio.core import builder, project
from studio.core.model import Node
from studio.engineering.service import Service
from studio.ui.main_window import MainWindow
from studio.ui.plots import evaluate_derived


def settle(window):
    deadline = time.monotonic()+300
    idle = 0
    while idle < 10:
        QApplication.processEvents()
        time.sleep(.01)
        idle = 0 if window.busy() else idle+1
        if time.monotonic() > deadline:
            raise TimeoutError()


def probe(folder):
    app = QApplication.instance() or QApplication([])
    for key in ("warning", "critical", "information", "question"):
        setattr(QMessageBox, key, staticmethod(lambda *args: 0))
    w = MainWindow(None, show_new=False)
    w.qs = QSettings(str(folder/"settings.ini"), QSettings.IniFormat)
    w.no_modal = True
    w.show()
    try:
        m = builder.new_model("2D", ["ht"], "stationary")
        m.create("geom.rectangle", m.component.child("geometry"), index=0)
        n = builder.add_feature(m, m.component.child("physics.ht"), "ht.temperature", [1], T0="300[K]")
        w._set_model(m, None, project.new_workdir())
        w.build_geometry()
        settle(w)
        w.tree.refresh(select=n)
        settle(w)
        editor = w.settings.editor("T0")
        QTest.mouseClick(editor, Qt.LeftButton)
        editor.selectAll()
        QTest.keyClicks(editor, "2[m]")
        QTest.keyClick(editor, Qt.Key_Return)
        settle(w)
        assert editor.blocking and n.get("T0") == "300[K]" and editor.text() == "2[m]"
        assert "[K] expected" in editor.note.text()
        editor.selectAll()
        QTest.keyClicks(editor, "310[K]")
        QTest.keyClick(editor, Qt.Key_Return)
        settle(w)
        assert n.get("T0") == "310[K]"
        w.dirty = False
        with Service.create(folder/"service") as service:
            service.export_copy(folder/"manual.esm", 1)
        w.open_file(str(folder/"manual.esm"))
        settle(w)
        m = w.model
        assert m.root.label == "busbar_tutorial"
        w.set_selection(m.by_tag("pot1"), entities=m.by_tag("pot1").selection.entities)
        table = [dict(row) for row in m.by_tag("param").get("table")]
        next(r for r in table if r["name"] == "wbb")["expr"] = "50[mm]"
        w.set_prop(m.by_tag("param"), "table", table)
        assert w.mesh_stale and w.geo_stale
        st = m.studies()[0]
        w.compute(st)
        settle(w)
        sol = w.solution_of(builder.solution_dataset(m, st))
        assert sol.meta["returncode"] == 0 and sol.meta["status"] == "converged"
        record = dict(draft="2[m]", retained="300[K]", corrected="310[K]", status=sol.meta["status"],
                      potential=m.by_tag("pot1").selection.to_dict(), nodes=len(sol.topo.nodes))
        for kind, key in [("eval.avg", "volume_mean"), ("eval.max", "maximum"), ("eval.min", "minimum")]:
            node = Node(kind, props={"exprs": [{"expr": "T", "unit": "K"}]})
            cols, rows = evaluate_derived(node, m, sol, [0], None)
            record[key] = rows[0][0]
        assert record["maximum"] > 300 and record["maximum"] - record["minimum"] < 10
        (folder/"qt.json").write_text(json.dumps(record, indent=2))
    finally:
        w.dirty = False
        w.stop_job()
        w.close()
        app.processEvents()


if __name__ == "__main__":
    probe(Path(sys.argv[1]))
