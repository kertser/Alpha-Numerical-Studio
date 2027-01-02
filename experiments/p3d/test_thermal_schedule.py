"""Check the native time-table load at saved Elmer times and its sealed provenance."""

import numpy as np
import pytest

from experiments.p3b2.test_science import Author, run_job
from studio.engineering import quadrature
from studio.engineering.contracts import Error, digest
from studio.engineering.fields import solution_archive
from studio.engineering.service import Service


def heat_bar(editor, dimension):
    editor.edit("component", dimension=dimension)
    if dimension == "3D":
        editor.insert("block", w="30[mm]", d="10[mm]", h="4[mm]")
    elif dimension == "2D":
        editor.insert("rectangle", w="30[mm]", h="10[mm]")
    else:
        editor.insert("rectangle", x="10[mm]", w="10[mm]", h="30[mm]")
    editor.prepare()
    editor.interface("ht")
    editor.interface("time")
    editor.assign("material", [1], k="10[W/(m*K)]", rho="1000[kg/m^3]", Cp="800[J/(kg*K)]")
    editor.assign("ht.init", T0="293.15[K]")
    editor.size("4[mm]")
    axis = 1 if dimension == "2Daxi" else 0
    face, = [b["number"] for b in editor.shape["entities"]["boundary"]
             if np.allclose(b["bounds"][axis::3], .03, atol=1e-10)]
    return editor.science()["study"], face


def tridiagonal(diagonal, off_diagonal, rhs):
    diagonal = diagonal.copy()
    rhs = rhs.copy()
    cells = len(diagonal)
    for cell in range(1, cells):
        ratio = off_diagonal / diagonal[cell - 1]
        diagonal[cell] -= ratio * off_diagonal
        rhs[cell] -= ratio * rhs[cell - 1]
    solution = rhs / diagonal
    for cell in range(cells - 2, -1, -1):
        solution[cell] -= off_diagonal * solution[cell + 1] / diagonal[cell]
    return solution


def film_reference(times, film, ambient, *, cells, dt):
    """One-dimensional cell balances with the half-cell and film resistances in series."""
    dx = .03 / cells
    capacity = 800000 * dx
    conductance = 10 / dx
    solution = np.full(cells, 293.15)
    previous = solution.copy()
    off_diagonal = -dt * conductance / capacity
    saved = {}
    for step in range(1, round(times[-1]/dt) + 1):
        time = step * dt
        h = np.interp(time, *zip(*film, strict=True))
        outside = np.interp(time, *zip(*ambient, strict=True))
        transfer = 1 / (dx/20 + 1/h)
        mass = 1 if step == 1 else 1.5
        diagonal = np.full(cells, mass - 2*off_diagonal)
        diagonal[0] += off_diagonal
        diagonal[-1] += dt*(transfer-conductance)/capacity
        rhs = solution.copy() if step == 1 else 2*solution - .5*previous
        rhs[-1] += dt * transfer * outside / capacity
        previous, solution = solution, tridiagonal(diagonal, off_diagonal, rhs)
        if time in times:
            surface = outside - transfer*(outside-solution[-1])/h
            saved[time] = (float(solution.mean()), surface)
    return [saved[time] for time in times]


@pytest.mark.parametrize("dimension", ["2D", "2Daxi", "3D"])
def test_transient_film_coefficient_and_external_temperature(tmp_path, dimension):
    with Service.blank(tmp_path/"film-cycle") as service:
        a = Author(service)
        study, face = heat_bar(a, dimension)
        config = dict(study=study, interval="20[s]", outputs=4, substeps=20, bdf="2")
        if dimension != "2Daxi":
            config["monitor"] = False
        a.edit("configure-time", **dict(config, outputs=5))
        film = [(0, 40), (7.1, 110), (80, 65)]
        ambient = [(0, 293.15), (9.3, 335.15), (35, 335.15), (65, 285.15), (80, 285.15)]
        for name, unit, table in (("film", "W/(m^2*K)", film), ("bath", "K", ambient),
                                  ("negativeFilm", "W/(m^2*K)", [(0, 30), (80, -1)])):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s",
                   output_unit=unit, table=[dict(x=f"{t}[s]", y=f"{v}[{unit}]") for t, v in table])
        bc = dict(kind="ht.heatflux", build=a.shape["build"], variant="convective", numbers=[face])
        with pytest.raises(Error, match="nonpositive"):
            a.edit("assign", **bc, fields=dict(h="negativeFilm(t)", Text="bath(t)"))
        a.edit("assign", **bc, fields=dict(h="film(t)", Text="bath(t)"))
        assert [ref["code"] for ref in a.science()["issue_refs"].values()].count("thermal-time-coverage") == 2
        a.edit("configure-time", **config)
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
        result = job["result"]
        schedules = {law["table"]: law for law in result["heat_schedules"]}
        assert schedules["film"]["field"] == "Heat transfer coefficient"
        assert schedules["bath"]["field"] == "External temperature"
        assert schedules["film"]["samples"] == [list(row) for row in film]
        assert schedules["bath"]["samples"] == [list(row) for row in ambient]
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        times = [20, 40, 60, 80]
        reference = film_reference(times, film, ambient, cells=240, dt=.05)
        np.testing.assert_allclose(film_reference(times, film, ambient, cells=120, dt=.1),
                                   reference, atol=.001, rtol=0)
        with solution_archive(service.artifact(address), source) as sol:
            xyz = sol.topo.nodes * sol.scale
            axi = dimension == "2Daxi"
            for index, frame in enumerate(sol.frames):
                assert frame.value == times[index]
                data = sol.arrays(index)["temperature"]
                bulk, volume = quadrature.integrate(xyz, sol.topo.bulk[1], data, axi)
                surface, area = quadrature.integrate(xyz, sol.topo.bnd[face], data, axi)
                np.testing.assert_allclose([bulk/volume, surface/area], reference[index], atol=.01, rtol=0)


def radiation_reference(times, emissivity, ambient, *, cells, dt):
    """Solve the boundary flux from the cell system's response to unit inward flux."""
    dx = .03 / cells
    capacity = 800000 * dx
    off_diagonal = -10 * dt / (dx * capacity)
    load = np.zeros(cells)
    load[-1] = dt / capacity
    systems = []
    for mass in (1, 1.5):
        diagonal = np.full(cells, mass - 2*off_diagonal)
        diagonal[[0, -1]] += off_diagonal
        response = tridiagonal(diagonal, off_diagonal, load)
        systems.append((diagonal, response))
    solution = np.full(cells, 293.15)
    previous = solution.copy()
    saved = {}
    for step in range(1, round(times[-1]/dt) + 1):
        time = step * dt
        eps = np.interp(time, *zip(*emissivity, strict=True))
        outside = np.interp(time, *zip(*ambient, strict=True))
        diagonal, response = systems[int(step > 1)]
        rhs = solution if step == 1 else 2*solution - .5*previous
        insulated = tridiagonal(diagonal, off_diagonal, rhs)
        resistance = response[-1] + dx/20
        lo, hi = sorted((0., (outside - insulated[-1])/resistance))
        for _ in range(36):
            inward = (lo + hi) / 2
            surface = insulated[-1] + inward*resistance
            residual = inward - eps*5.670374419e-8*(outside**4 - surface**4)
            if residual > 0:
                hi = inward
            else:
                lo = inward
        previous, solution = solution, insulated + inward*response
        if time in times:
            saved[time] = (float(solution.mean()), surface, inward)
    return [saved[time] for time in times]


@pytest.mark.parametrize("dimension", ["2D", "2Daxi", "3D"])
def test_transient_radiative_ambient_and_emissivity(tmp_path, dimension):
    with Service.blank(tmp_path/"radiation-cycle") as service:
        a = Author(service)
        study, face = heat_bar(a, dimension)
        a.edit("configure-time", study=study, interval="20[s]", outputs=4, substeps=32, bdf="2")
        emissivity = [(0, 0), (8.7, .65), (47.2, .9), (80, .4)]
        ambient = [(0, 293.15), (10.3, 650), (33.6, 650), (55, 270), (80, 270)]
        for name, unit, table in (("emissivity", "1", emissivity), ("radiativeBath", "K", ambient),
                                  ("invalidEmissivity", "1", [(0, .5), (80, 1.1)])):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s",
                   output_unit=unit, table=[dict(x=f"{t}[s]", y=f"{v}[{unit}]") for t, v in table])
        with pytest.raises(Error, match="range"):
            a.assign("ht.radiation", [face], eps="invalidEmissivity(t)", Tamb="radiativeBath(t)")
        a.assign("ht.radiation", [face], eps="emissivity(t)", Tamb="radiativeBath(t)")
        view = a.science()
        assert not view["diagnostics"], view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])
        job = run_job(a, "compute", study=study, mesh=mesh["run"])
        result = job["result"]
        schedules = {law["table"]: law for law in result["heat_schedules"]}
        assert schedules["emissivity"]["samples"] == [list(row) for row in emissivity]
        assert schedules["radiativeBath"]["samples"] == [list(row) for row in ambient]
        source = result["source"]
        address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
        times = [20, 40, 60, 80]
        reference = np.array(radiation_reference(times, emissivity, ambient, cells=240, dt=.05))
        np.testing.assert_allclose(radiation_reference(times, emissivity, ambient, cells=120, dt=.1),
                                   reference, atol=.4, rtol=0)
        assert reference[0, 2] > 0 > reference[-1, 2]
        with solution_archive(service.artifact(address), source) as sol:
            xyz = sol.topo.nodes * sol.scale
            axi = dimension == "2Daxi"
            for index, frame in enumerate(sol.frames):
                assert frame.value == times[index]
                data = sol.arrays(index)["temperature"]
                bulk, volume = quadrature.integrate(xyz, sol.topo.bulk[1], data, axi)
                surface, area = quadrature.integrate(xyz, sol.topo.bnd[face], data, axi)
                np.testing.assert_allclose([bulk/volume, surface/area], reference[index, :2], atol=.04, rtol=0)


def test_thermal_time_tables_control_flux_source_and_prescribed_temperature(tmp_path):
    with Service.blank(tmp_path / "thermal-schedules") as service:
        a = Author(service)
        a.block()
        a.interface("ht")
        a.interface("time")
        a.assign("material", [1], k="10[W/(m*K)]", rho="1000[kg/m^3]", Cp="800[J/(kg*K)]")
        a.assign("ht.init", T0="300[K]")
        a.size()
        study = a.science()["study"]
        config = dict(study=study, interval="0.5[s]", outputs=4, substeps=10, monitor=False, bdf="2")
        a.edit("configure-time", **dict(config, outputs=5))
        for name, unit, knots in (
            ("heater", "W/m^3", [(0, 16000), (2, 48000)]),
            ("surfaceFlux", "W/m^2", [(0, 400), (2, 800)]),
            ("wallCycle", "K", [(0, 300), (.7, 307), (2, 310)]),
        ):
            a.edit("define", kind="func.interp", name=name, argument="time", argument_unit="s",
                   output_unit=unit, table=[dict(x=f"{t}[s]", y=f"{v}[{unit}]") for t, v in knots])
        left, right = [
            next(face["number"] for face in a.shape["entities"]["boundary"]
                 if np.allclose(face["bounds"][::3], x, atol=1e-9))
            for x in (0., .1)
        ]
        a.assign("ht.source", [1], Q0="heater(t)")
        a.edit("assign", kind="ht.heatflux", variant="general", numbers=[right],
               build=a.shape["build"], fields={"q0": "surfaceFlux(t)"})
        assert [ref["code"] for ref in a.science()["issue_refs"].values()].count("thermal-time-coverage") == 2
        a.edit("configure-time", **config)
        view = a.science()
        assert not view["diagnostics"]
        mesh = run_job(a, "generate-mesh", component=view["component"])["run"]

        def archive(job):
            source = job["result"]["source"]
            address = dict(version=1, project=service.project, run=job["run"], artifact=source["artifact"])
            return solution_archive(service.artifact(address), source)

        first = run_job(a, "compute", study=study, mesh=mesh)
        schedules = {law["table"]: law for law in first["result"]["heat_schedules"]}
        assert schedules.keys() == {"heater", "surfaceFlux"}
        assert schedules["surfaceFlux"]["entities"] == [right]
        assert schedules["heater"]["samples"] == [[0., 16000.], [2., 48000.]]
        for law in schedules.values():
            assert law["checksum"] == digest({key: val for key, val in law.items() if key != "checksum"})
        with archive(first) as sol:
            xyz = sol.topo.nodes * sol.scale
            domains = sol.topo.bulk[1]
            for i, frame in enumerate(sol.frames):
                total, volume = quadrature.integrate(xyz, domains, sol.arrays(i)["temperature"], False)
                assert abs(total/volume - (300 + (20000*frame.value + 9000*frame.value**2)/800000)) < 7e-5
        boundary = a.assign("ht.temperature", [left], T0="wallCycle(t)")
        a.edit("configure-time", **config, heat_monitors=[boundary])
        second = run_job(a, "compute", study=study, mesh=mesh)
        with archive(second) as sol:
            boundary_nodes = sol._node_mask("boundary", [left])
            for i, frame in enumerate(sol.frames):
                wanted = np.interp(frame.value, [0., .7, 2.], [300., 307., 310.])
                np.testing.assert_allclose(sol.arrays(i)["temperature"][boundary_nodes], wanted, atol=1e-8, rtol=0.)
        assert len(second["result"]["heat_monitors"][0]["samples"]) == 40
