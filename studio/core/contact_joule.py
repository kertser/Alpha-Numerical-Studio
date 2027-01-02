"""Recover stationary contact dissipation from the two native potential traces."""
from dataclasses import dataclass
import hashlib
import math
import re

import numpy as np


@dataclass(frozen=True)
class ScheduledEdgeHeat:
    origin: float
    length: float
    jump: np.ndarray
    resistance: float
    power_scale: tuple[float, float]
    trace_error: float


@dataclass(frozen=True)
class ContactHeat:
    pair: str
    tangent: int
    source: tuple[int, ...]
    destination: tuple[int, ...]
    coordinates: np.ndarray
    flux_density: np.ndarray
    power: float
    revolved: bool
    source_fraction: float
    measure: float
    scheduled_shape: ScheduledEdgeHeat | None = None
    resistance_result: dict | None = None

    def record(self):
        record = dict(pair=self.pair, tangent=self.tangent, source=self.source, destination=self.destination,
                      coordinates_m=self.coordinates.tolist(), flux_density_W_m2=self.flux_density.tolist(),
                      source_fraction=self.source_fraction,
                      **({"power_W": self.power, "revolved": True} if self.revolved else {"power_W_per_m": self.power}))
        if self.resistance_result:
            record["resistance_result"] = self.resistance_result
        if shape := self.scheduled_shape:
            record.update(jump_coefficients_V=shape.jump.tolist(), flux_scale=list(shape.power_scale),
                          maximum_trace_error_V=shape.trace_error)
        return record

    def flux_expression(self, share, side, symbols):
        shape = self.scheduled_shape
        u = f"(({symbols[self.tangent]}-({shape.origin:.17g}))/({shape.length:.17g}))"
        a, b, c = shape.jump
        edge_scale = shape.power_scale[side]/shape.resistance
        return f"({share*edge_scale:.17g})*(({a:.17g})+({b:.17g})*{u}+({c:.17g})*{u}^2)^2"

    def sif_flux(self, share, _side):
        entries = "\n".join(f"      {s:.17g} {q*share:.17g}"
                             for s, q in zip(self.coordinates, self.flux_density, strict=True))
        return f"Variable Coordinate {self.tangent+1}\n    Real\n{entries}\n    End"


@dataclass(frozen=True)
class FaceResistance:
    samples: list
    temperature: np.ndarray
    summary: dict
    flux_error: float


@dataclass(frozen=True)
class FaceContactHeat:
    pair: str
    source: tuple[int, ...]
    destination: tuple[int, ...]
    axes: tuple[int, int]
    low: np.ndarray
    spans: np.ndarray
    coefficients: np.ndarray
    resistance: float
    power: float
    trace_error: float
    power_scale: tuple[float, float]
    source_fraction: float
    law: FaceResistance | None = None

    @property
    def resistance_result(self):
        return self.law.summary if self.law else None

    def record(self):
        record = dict(pair=self.pair, source=self.source, destination=self.destination, spatial=True,
                      tangent_axes=list(self.axes), origin_m=self.low.tolist(), spans_m=self.spans.tolist(),
                      area_m2=float(np.prod(self.spans)), jump_coefficients_V=self.coefficients.tolist(),
                      resistance_ohm_m2=self.resistance, maximum_trace_error_V=self.trace_error,
                      flux_scale=list(self.power_scale), source_fraction=self.source_fraction, power_W=self.power)
        if self.law:
            record.update(resistance_result=self.law.summary, resistance_samples=self.law.samples,
                          temperature_coefficients_K=self.law.temperature.tolist(),
                          maximum_relative_flux_error=self.law.flux_error)
        return record

    def flux_expression(self, share, side, symbols):
        u, v = [f"(({symbols[axis]}-({low:.17g}))/({span:.17g}))"
                for axis, low, span in zip(self.axes, self.low, self.spans, strict=True)]
        basis = ("1", u, v, f"{u}^2", f"{u}*{v}", f"{v}^2")

        def polynomial(coefficients):
            return "+".join(f"({value:.17g})*{term}" for value, term in zip(coefficients, basis, strict=True))

        jump = polynomial(self.coefficients)
        if self.law:
            return f"({share*self.power_scale[side]:.17g})*({jump})^2/({self.law.summary['table']}({polynomial(self.law.temperature)}))"
        return f"({share*self.power_scale[side]/self.resistance:.17g})*({jump})^2"

    def sif_flux(self, share, side):
        expression = self.flux_expression(share, side, ("tx(0)", "tx(1)", "tx(2)"))
        return f'Variable Coordinate\n    Real MATC "{expression}"'


@dataclass(frozen=True)
class IndependentContactHeat:
    pair: str
    source: tuple[int, ...]
    destination: tuple[int, ...]
    source_fraction: float
    axes: tuple[int, ...]
    origin: tuple[float, ...]
    spans: tuple[float, ...]
    resistance: float
    power_matrix: np.ndarray
    coefficients: np.ndarray
    degrees: tuple[tuple[int, ...], ...]
    trace_error: float

    def record(self, *, normalized=False):
        if len(self.axes) == 1:
            geometry = dict(tangent=self.axes[0], origin_m=self.origin[0], length_m=self.spans[0])
            power_unit = "W_per_m"
        else:
            geometry = dict(spatial=True, tangent_axes=list(self.axes), origin_m=list(self.origin),
                            spans_m=list(self.spans), area_m2=math.prod(self.spans))
            power_unit = "W"
        power_key = "power_matrix_" + power_unit + ("" if normalized else "_V2")
        return dict(pair=self.pair, source=list(self.source), destination=list(self.destination),
                    source_fraction=self.source_fraction, **geometry,
                    **{power_key: self.power_matrix.tolist()}, jump_coefficients=self.coefficients.tolist(),
                    maximum_relative_trace_error=self.trace_error)

    def flux_expression(self, share, side, symbols, excitation):
        coordinates = [f"(({symbols[axis]}-({origin:.17g}))/({span:.17g}))"
                       for axis, origin, span in zip(self.axes, self.origin, self.spans, strict=True)]

        def horner(terms, coordinate):
            folded = terms[-1]
            for term in reversed(terms[:-1]):
                folded = f"({term}+{coordinate}*{folded})"
            return folded

        terms = []
        for level, coefficients in zip(excitation, self.coefficients[side].T, strict=True):
            count = max(powers[0] for powers in self.degrees)+1
            rows = [[] for _ in range(count)]
            for powers, value in zip(self.degrees, coefficients, strict=True):
                rows[powers[0]].append(f"({value:.17g})")
            if len(coordinates) == 2:
                along_first = [horner(row, coordinates[1]) for row in rows]
            else:
                along_first = [row[0] for row in rows]
            polynomial = horner(along_first, coordinates[0])
            terms.append(f"({level})*({polynomial})")
        return f"({share/self.resistance:.17g})*({'+'.join(terms)})^2"



def resistance_table_name(expression):
    match = re.fullmatch(r"\s*([A-Za-z]\w*)\(\s*T\s*\)\s*", expression)
    return match[1] if match else None


def voltage_program(expression, spatial=False):
    """Recognize a time-only voltage table or that table times a parenthesized shape."""
    suffix = r"(?:\*\s*\((.+)\)\s*)?" if spatial else ""
    return re.fullmatch(r"\s*([A-Za-z]\w*)\(\s*t\s*\)\s*"+suffix, expression)


def prescribed_drives(interface):
    return [node for node in interface.children
            if node.enabled and not node.meta.get("default") and node.kind in ("ec.pot", "ec.ncd", "ec.ground")
            and node.selection is not None and (node.selection.all or node.selection.entities)]


def voltage_pair(interface, constant):
    """Two uniform Dirichlet laws, with no other voltage reference or current input."""
    inputs = prescribed_drives(interface)
    if any(node.kind == "ec.ground" for node in inputs):
        return None
    potentials = [(node, voltage_program(node.get("V0"))) for node in inputs if node.kind == "ec.pot"]
    if not any(match for _, match in potentials):
        return None
    error = "Assign two uniform terminal potentials with time tables or constants, and insulate the remaining exterior."
    if len(potentials) != 2 or any(node.kind == "ec.ncd" and constant(node, "Jn", node.get("Jn")) != 0.
                                  for node in inputs):
        raise ValueError(error)
    pair = []
    for node, match in potentials:
        level = None if match else constant(node, "V0", node.get("V0"))
        if not match and (level is None or not np.isfinite(level)):
            raise ValueError(error)
        pair.append(dict(tag=node.tag, label=node.label, **({"table": match[1]} if match else {"constant_V": level})))
    return pair


def independent_voltage_tables(interface, constant):
    """Two Cartesian voltage programs with independent spatial shapes."""
    inputs = [(node, voltage_program(node.get("V0"), spatial=True))
              for node in prescribed_drives(interface) if node.kind == "ec.pot"]
    tables = sorted({match[1] for _, match in inputs if match})
    if len(tables) < 2 or not any(match and match[2] for _, match in inputs):
        return None
    if (len(tables) != 2 or any(not match and constant(node, "V0", node.get("V0")) != 0. for node, match in inputs)
            or any(node.kind == "ec.ncd" and constant(node, "Jn", node.get("Jn")) != 0.
                   for node in prescribed_drives(interface))):
        raise ValueError("Use two scheduled voltage programs with zero static potentials and no applied current density.")
    return tables


def mixed_drive_programs(interface, constant):
    """One potential table and one inward current-density table on a Cartesian joint."""
    kinds = {"ec.pot": ("V0", "voltage_V"), "ec.ncd": ("Jn", "current_density_A_m2")}
    schedules = []
    static = []
    for node in prescribed_drives(interface):
        if node.kind not in kinds:
            continue
        key, quantity = kinds[node.kind]
        expression = node.get(key)
        match = voltage_program(expression, spatial=node.kind == "ec.pot")
        if match:
            schedules.append((match[1], quantity))
        else:
            static.append((node, key, expression))
    programs = sorted(set(schedules))
    if len({quantity for _, quantity in programs}) != 2:
        return None
    if (len(programs) != 2 or programs[0][0] == programs[1][0]
            or any(constant(node, key, expression) != 0. for node, key, expression in static)):
        raise ValueError("Use one voltage table, one current-density table and zero static inputs on the resistive contact.")
    return [dict(table=table, quantity=quantity) for table, quantity in programs]


def independent_voltage_samples(names, tables, end=None):
    knots = {t for name in names for t, _ in tables[name]}
    if end is not None:
        knots = {t for t in knots if 0. < t < end} | {0., end}
    knots = sorted(knots)
    samples = np.column_stack([knots, *(np.interp(knots, *np.asarray(tables[name]).T) for name in names)])
    scales = np.max(abs(samples[:, 1:]), axis=0)
    normalized = samples[:, 1:]/np.where(scales > 0, scales, 1.)
    first = np.argmax(np.linalg.norm(normalized, axis=1))
    areas = abs(_cross(normalized[first], normalized))
    second = areas.argmax()
    if areas[second] < 1e-3:
        raise ValueError("Give the two drive tables independently varying values over the study.")
    return samples, samples[[first, second]]



def voltage_pair_samples(terminals, tables):
    knots = sorted({t for row in terminals if "table" in row for t, _ in tables[row["table"]]})
    values = [np.interp(knots, *np.asarray(tables[row["table"]]).T) if "table" in row
              else np.full(len(knots), row["constant_V"]) for row in terminals]
    return np.column_stack([knots, *values])


def scheduled_drive(interface, constant, spatial=False):
    """Locate a shared voltage or uniform current-density table for a linear drive."""
    inputs = [(node, key, node.get(key)) for node in prescribed_drives(interface)
              for key in ({"ec.pot": ("V0",), "ec.ncd": ("Jn",)}.get(node.kind, ()))]
    varying = [(node, key, expression, voltage_program(expression, spatial and node.kind == "ec.pot"))
               for node, key, expression in inputs]
    drives = {(match[1], node.kind) for node, _, _, match in varying if match}
    if not drives:
        return None
    if len(drives) != 1 or any(not match and constant(node, key, expression) != 0
                               for node, key, expression, match in varying):
        raise ValueError("Use one shared voltage or current-density table, ground and zero static inputs for scheduled contact heating.")
    table, kind = drives.pop()
    return table, "voltage_V" if kind == "ec.pot" else "current_density_A_m2"


def potential_checksum(potential):
    return hashlib.sha256(np.asarray(potential, dtype="<f8").tobytes()).hexdigest()


def _trace(xyz, groups, potential, tangent, tolerance):
    elements = []
    for kind, nodes in groups:
        if kind not in (1, 8):
            raise ValueError("Contact heating requires linear or quadratic line elements on the joint.")
        coordinate = xyz[nodes, tangent]
        order = np.argsort(coordinate, axis=1)
        abscissae = np.take_along_axis(coordinate, order, axis=1)
        values = np.take_along_axis(potential[nodes], order, axis=1)
        if kind == 1:
            values = np.column_stack((values[:, 0], values.mean(axis=1), values[:, -1]))
        elif np.any(np.abs(abscissae[:, 1]-abscissae.mean(axis=1)) > tolerance):
            raise ValueError("Contact heating requires straight quadratic edges with centred middle nodes.")
        elements.extend(zip(abscissae[:, 0], abscissae[:, -1], values, strict=True))
    if not elements:
        raise ValueError("The electrical contact side has no line elements.")
    starts, ends, rows = (np.asarray(part) for part in zip(*sorted(elements, key=lambda row: row[0]), strict=True))
    if np.any(ends-starts <= tolerance) or np.any(np.abs(starts[1:]-ends[:-1]) > tolerance):
        raise ValueError("Contact heating requires complete and ordered traces on both sides.")
    return starts, ends, rows


def _value(trace, x):
    starts, ends, rows = trace
    cell = np.clip(np.searchsorted(ends, x, side="left"), 0, len(ends)-1)
    local = np.clip((x-starts[cell])/(ends[cell]-starts[cell]), 0., 1.)
    left, middle, right = rows[cell].T
    return (1-local)*(1-2*local)*left + 4*local*(1-local)*middle + local*(2*local-1)*right


def _face_basis(u, v):
    return np.column_stack((np.ones_like(u), u, v, u*u, u*v, v*v))


def _cross(a, b):
    return a[..., 0]*b[..., 1]-a[..., 1]*b[..., 0]


def _overlap(first, second):
    """Clip one normalized triangle to the three closed half-planes of the other."""
    if _cross(second[1]-second[0], second[2]-second[0]) < 0.:
        second = second[::-1]
    polygon = first
    for edge_start, edge_end in zip(second, np.roll(second, -1, axis=0), strict=True):
        if not len(polygon):
            break
        distance = _cross(edge_end-edge_start, np.asarray(polygon)-edge_start)
        clipped = []
        previous, d0 = polygon[-1], distance[-1]
        for current, d1 in zip(polygon, distance, strict=True):
            if (d0 >= 0) != (d1 >= 0):
                clipped.append(previous + d0/(d0-d1)*(current-previous))
            if d1 >= 0:
                clipped.append(current)
            previous, d0 = current, d1
        polygon = clipped
    return np.asarray(polygon)


def _face_overlap_samples(sides, order):
    """Integrate where each triangle from one P2 trace overlaps the other."""
    first, second = [side[0] for side in sides]
    bounds = [(vertices.min(axis=1), vertices.max(axis=1)) for vertices in (first, second)]
    inverse = [np.linalg.inv(np.swapaxes(vertices[:, 1:]-vertices[:, :1], 1, 2)) for vertices in (first, second)]
    bins = min(128, math.ceil(math.sqrt(len(second))))
    bucket = {}

    def tiles(extent, index):
        low, high = (np.minimum(bins-1, np.floor(limits[index]*bins).astype(int)) for limits in extent)
        return ((u, v) for u in range(low[0], high[0]+1) for v in range(low[1], high[1]+1))

    for j in range(len(second)):
        for key in tiles(bounds[1], j):
            bucket.setdefault(key, []).append(j)
    root, weight = np.polynomial.legendre.leggauss(order)
    t, s = (component.ravel() for component in np.meshgrid((root+1)/2, (root+1)/2))
    weights = (np.outer(weight, weight).ravel()/4)*(1-s)
    areas = []

    def value(side, index, q):
        vertices, potentials = sides[side]
        b, c = (np.matmul(q-vertices[index, 0], inverse[side][index].T)).T
        a = 1-b-c
        shape = np.column_stack((a*(2*a-1), b*(2*b-1), c*(2*c-1), 4*a*b, 4*b*c, 4*c*a))
        return shape @ potentials[index].reshape(6, -1)

    for i in range(len(first)):
        matches = {j for key in tiles(bounds[0], i) for j in bucket.get(key, ())}
        for j in sorted(matches):
            if np.any(bounds[0][0][i] > bounds[1][1][j]) or np.any(bounds[1][0][j] > bounds[0][1][i]):
                continue
            polygon = _overlap(first[i], second[j])
            for k in range(1, len(polygon)-1):
                a, b, c = polygon[0], polygon[k], polygon[k+1]
                jac = abs(_cross(b-a, c-a))
                if jac <= 1e-16:
                    continue
                points = a + s[:, None]*(b-a) + ((1-s)*t)[:, None]*(c-a)
                areas.append(jac/2)
                yield points, jac*weights, value(0, i, points), value(1, j, points)
    if not math.isclose(math.fsum(areas), 1., abs_tol=1e-9, rel_tol=0):
        raise ValueError("The two native spatial potential traces must cover the full common rectangle.")


def _face_power_matrix(sides, resistance):
    """Integrate all products of potential jumps on the two native P2 traces."""
    integrals = []
    for _, weights, source, destination in _face_overlap_samples(sides, 3):
        jump = source-destination
        integrals.append((jump.T @ (weights[:, None]*jump))/resistance)
    return np.sum(integrals, axis=0)


def _surface_traces(xyz, groups, nodes, potential):
    normal = int(np.argmin(np.ptp(xyz[nodes[0]], axis=0)))
    axes = tuple(axis for axis in range(3) if axis != normal)
    points = [xyz[side][:, axes] for side in nodes]
    low, high = points[0].min(axis=0), points[0].max(axis=0)
    spans = high-low
    tolerance = 1e-9*spans.max()
    if (spans.min() <= tolerance or np.ptp(xyz[np.concatenate(nodes), normal]) > tolerance
            or np.intersect1d(*nodes).size or not all(np.allclose(limit, actual, rtol=0, atol=tolerance)
                 for limit, actual in zip((low, high), (points[1].min(axis=0), points[1].max(axis=0)), strict=True))):
        raise ValueError("Spatial contact heat requires coincident Cartesian rectangles on separate meshes.")
    sides, samples = [], []
    for side in groups:
        if len(side) != 1 or side[0][0] != 9:
            raise ValueError("Spatial contact heat requires quadratic triangular faces on both sides.")
        triangle = xyz[side[0][1]][:, :, axes]
        corners, midsides = triangle[:, :3], triangle[:, 3:]
        if not np.allclose(midsides, .5*(corners + np.roll(corners, -1, axis=1)), rtol=0, atol=tolerance):
            raise ValueError("Spatial contact heat requires straight sides with centred quadratic nodes.")
        first, second = corners[:, 1]-corners[:, 0], corners[:, 2]-corners[:, 0]
        areas = .5*np.abs(_cross(first, second))
        if not np.isclose(areas.sum(), np.prod(spans), rtol=1e-7, atol=0):
            raise ValueError("Both spatial contact sides must cover the complete rectangular interface.")
        sides.append(((corners-low)/spans, potential[side[0][1]]))
        # The midside functions each integrate to one third of triangle area.
        samples.append((areas, ((midsides-low)/spans).reshape(-1, 2)))
    return axes, low, spans, points, sides, samples


def _surface_profile(xyz, groups, nodes, potential, contact, temperature):
    fields = potential if temperature is None else np.column_stack((potential, temperature))
    axes, low, spans, points, sides, samples = _surface_traces(xyz, groups, nodes, fields)
    coefficients, errors = [], []
    for indices, xy in zip(nodes, points, strict=True):
        basis = _face_basis(*((xy-low)/spans).T)
        values = potential[indices]
        # Removing the mean reduces cancellation when the voltage jump is small.
        offset = float(values.mean())
        polynomial, _, rank, _ = np.linalg.lstsq(basis, values-offset, rcond=None)
        polynomial[0] += offset
        if rank != 6:
            raise ValueError("The native spatial trace does not determine a quadratic potential.")
        errors.append(float(np.max(np.abs(basis @ polynomial-values))))
        coefficients.append(polynomial)
    jump = coefficients[0]-coefficients[1]
    trace_error = max(errors)
    jump_error = sum(errors)
    coordinates = np.vstack(points)
    voltage = _face_basis(*((coordinates-low)/spans).T) @ jump
    # The thermal source is compact, with its spatial shape checked at native trace nodes.
    # Its integral is conserved against direct quadrature on the two original meshes.
    if jump_error > 1e-10 + .02*np.max(np.abs(voltage)):
        raise ValueError("The interface voltage is too irregular for a quadratic spatial heat distribution.")
    area = float(np.prod(spans))
    variable = None
    if law := contact.get("resistance_law"):
        variable, power, applied = _variable_face_loss(law, temperature[nodes[0]], (points[0]-low)/spans,
                                                       area, sides, samples, jump)
        resistance = variable.summary["mean_ohm_m2"]
    else:
        resistance = contact["resistance_ohm_m2"]
        power = float(_face_power_matrix(sides, resistance)[0, 0]*area)
        applied = [float(areas @ np.mean(((_face_basis(*uv.T) @ jump)**2).reshape(-1, 3), axis=1)/resistance)
                   for areas, uv in samples]
    fraction = contact.get("source_heat_fraction", .5)
    if not np.isfinite([power, *applied]).all() or not 0 <= fraction <= 1 or (power > 0 and min(applied) <= 0):
        raise ValueError("Spatial contact dissipation or heat partition is invalid.")
    power_scale = tuple(power/approximation if approximation else 1. for approximation in applied)
    return FaceContactHeat(contact["pair"], tuple(contact["source"]), tuple(contact["destination"]), axes,
                           low, spans, jump, resistance, power, trace_error, power_scale, fraction, variable)


def _variable_face_loss(law, source_temperature, points, area, sides, samples, jump):
    temperatures, resistances = np.asarray(law["samples"]).T
    bound = [float(source_temperature.min()), float(source_temperature.max())]
    basis = _face_basis(*points.T)
    offset = float(source_temperature.mean())
    polynomial, _, rank, _ = np.linalg.lstsq(basis, source_temperature-offset, rcond=None)
    polynomial[0] += offset
    if rank != 6:
        raise ValueError("The native spatial trace does not determine a quadratic temperature.")

    def resistance_at(values):
        if min(values) < temperatures[0]-1e-8 or max(values) > temperatures[-1]+1e-8:
            raise ValueError("The source-side temperature is outside the joint resistance table.")
        return np.interp(values, temperatures, resistances)

    def approximated_flux(uv):
        basis = _face_basis(*uv.T)
        return (basis @ jump)**2/resistance_at(basis @ polynomial)

    resistance_bounds = resistance_at(source_temperature)
    power = current = mean_resistance = peak = error = 0.
    for uv, w, source, destination in _face_overlap_samples(sides, 5):
        resistance = resistance_at(source[:, 1])
        voltage = source[:, 0]-destination[:, 0]
        flow = voltage/resistance
        density = voltage*flow
        power += w @ density
        current += w @ flow
        mean_resistance += w @ resistance
        peak = max(peak, float(density.max()))
        error = max(error, float(np.max(abs(approximated_flux(uv)-density))))
    if error > 1e-10 + .02*peak:
        raise ValueError("The native temperature and voltage traces are too irregular for a spatial contact heat profile.")
    applied = [float(areas @ np.mean(approximated_flux(uv).reshape(-1, 3), axis=1)) for areas, uv in samples]
    summary = dict(table=law["table"], temperature_range_K=bound,
                   resistance_range_ohm_m2=[float(resistance_bounds.min()), float(resistance_bounds.max())],
                   mean_ohm_m2=float(mean_resistance), current_A=float(current*area))
    return FaceResistance(law["samples"], polynomial, summary, error/peak if peak else 0.), float(power*area), applied


def spatial_flux_density(profile, points, side):
    uv = (points[:, profile["tangent_axes"]]-profile["origin_m"])/profile["spans_m"]
    basis = _face_basis(*uv.T)
    if samples := profile.get("resistance_samples"):
        temperature, resistance = np.asarray(samples).T
        local = np.interp(basis @ profile["temperature_coefficients_K"], temperature, resistance)
    else:
        local = profile["resistance_ohm_m2"]
    return profile["flux_scale"][side]*(basis @ profile["jump_coefficients_V"])**2/local


def _scheduled_edge_profile(xyz, groups, tangent, resistance, power, knots, jumps):
    origin, length = float(knots[0]), float(knots[-1]-knots[0])
    local = (knots-origin)/length
    coefficients = np.polynomial.polynomial.polyfit(local, jumps, 2)
    trace_error = float(np.max(abs(np.polynomial.polynomial.polyval(local, coefficients)-jumps)))
    if trace_error > 1e-10 + .02*float(np.max(abs(jumps))):
        raise ValueError("The interface voltage is too irregular for a quadratic edge heat distribution.")
    applied = []
    for side in groups:
        total = 0.
        for kind, cells in side:
            x = np.sort(xyz[cells, tangent], axis=1)
            voltage = np.polynomial.polynomial.polyval((x-origin)/length, coefficients)
            # Elmer applies the nodal source using the boundary element's interpolation.
            weights = np.array([1., 1.])/2 if kind == 1 else np.array([1., 4., 1.])/6
            total += float((x[:, -1]-x[:, 0]) @ (voltage**2 @ weights))/resistance
        applied.append(total)
    if not np.isfinite(applied).all() or (power > 0 and min(applied) <= 0):
        raise ValueError("The scheduled edge source has no finite native power.")
    scale = tuple(power/value if value else 1. for value in applied)
    return ScheduledEdgeHeat(origin, length, coefficients, resistance, scale, trace_error)


def independent_edge_profile(mesh, potentials, contact):
    xyz = mesh.nodes*mesh.scale
    groups, tangent, traces, breaks = _edge_traces(mesh, xyz, potentials, contact)
    resistance = contact["resistance_ohm_m2"]
    origin, length = float(breaks[0]), float(breaks[-1]-breaks[0])
    start, widths = breaks[:-1], np.diff(breaks)

    def jump(points):
        values = [np.column_stack([_value(trace, points) for trace in side]) for side in traces]
        return values[0]-values[1]

    roots, weights = np.polynomial.legendre.leggauss(3)
    points = start[:, None]+widths[:, None]*(roots+1)/2
    voltages = jump(points.ravel())
    power_weights = (widths[:, None]*weights/(2*resistance)).ravel()
    power = voltages.T @ (power_weights[:, None]*voltages)
    local = np.linspace(0., 1., 129)
    target = jump(origin+length*local)
    raw = np.polynomial.polynomial.polyfit(local, target, 5)
    check_points = np.unique(np.r_[local, (breaks-origin)/length, (points.ravel()-origin)/length])
    check_jump = jump(origin+length*check_points)
    coefficients, errors = [], []
    factor = _independent_power_factor(power)
    for side in groups:
        applied = np.zeros((2, 2))
        for kind, cells in side:
            x = np.sort(xyz[cells, tangent], axis=1)
            value = np.polynomial.polynomial.polyval((x-origin)/length, raw).transpose(1, 2, 0)
            weights = np.array([1., 1.])/2 if kind == 1 else np.array([1., 4., 1.])/6
            applied += np.einsum("n,nki,k,nkj->ij", (x[:, -1]-x[:, 0])/resistance, value, weights, value)
        adjusted = _conservative_coefficients(raw, applied, factor)
        delta = np.polynomial.polynomial.polyval(check_points, adjusted).T-check_jump
        errors.append(float(np.max(np.max(abs(delta), axis=0)/np.max(abs(check_jump), axis=0))))
        coefficients.append(adjusted)
    error = max(errors)
    if not np.isfinite(error) or error > .02:
        raise ValueError("The native contact voltage is too irregular for the independently scheduled edge source.")
    fraction = contact.get("source_heat_fraction", .5)
    if not 0 <= fraction <= 1:
        raise ValueError("The heat fraction assigned to the source side must be between zero and one.")
    return IndependentContactHeat(contact["pair"], tuple(contact["source"]), tuple(contact["destination"]),
                                  fraction, (tangent,), (origin,), (length,), resistance, power,
                                  np.asarray(coefficients), tuple((degree,) for degree in range(6)), error)


def _independent_power_factor(power):
    if not np.isfinite(power).all() or np.linalg.cond(power) > 1e8:
        raise ValueError("The two voltage programs must excite independent distributions of contact voltage.")
    return np.linalg.cholesky(power).T


def _conservative_coefficients(raw, applied, factor):
    try:
        # Match the integral of the square of every linear combination on each native side.
        correction = np.linalg.solve(np.linalg.cholesky(applied).T, factor)
    except np.linalg.LinAlgError as error:
        raise ValueError("The paired mesh cannot represent both contact voltage shapes.") from error
    return raw @ correction


def independent_face_profile(mesh, potentials, contact):
    xyz = mesh.nodes*mesh.scale
    groups = [[group for face in contact[side] for group in mesh.bnd[face]] for side in ("source", "destination")]
    nodes = [np.unique(np.concatenate([cells.ravel() for _, cells in side])) for side in groups]
    axes, low, spans, points, sides, samples = _surface_traces(xyz, groups, nodes, potentials.T)
    resistance = contact["resistance_ohm_m2"]
    power = _face_power_matrix(sides, resistance)*np.prod(spans)
    factor = _independent_power_factor(power)
    degrees = tuple((i, total-i) for total in range(6) for i in range(total+1))

    def design(uv):
        u, v = uv.T
        return np.column_stack([u**i*v**j for i, j in degrees])

    fits, errors, check = [], [], []
    for indices, xy in zip(nodes, points, strict=True):
        basis = design((xy-low)/spans)
        values = potentials[:, indices].T
        offset = values.mean(axis=0)
        coefficients, _, rank, _ = np.linalg.lstsq(basis, values-offset, rcond=None)
        if rank != len(degrees):
            raise ValueError("The paired mesh does not determine both spatial contact voltage distributions.")
        coefficients[0] += offset
        fits.append(coefficients)
        errors.append(np.max(abs(basis @ coefficients-values), axis=0))
        check.append(basis)
    raw = fits[0]-fits[1]
    check_basis = np.concatenate(check)
    scale = np.max(abs(check_basis @ raw), axis=0)
    coefficients = []
    error = 0.
    for areas, uv in samples:
        value = design(uv) @ raw
        weights = np.repeat(areas/(3*resistance), 3)
        adjusted = _conservative_coefficients(raw, value.T @ (weights[:, None]*value), factor)
        difference = np.max(abs(check_basis @ (adjusted-raw)), axis=0)
        error = max(error, float(np.max((errors[0]+errors[1]+difference)/scale)))
        coefficients.append(adjusted)
    if not np.isfinite(error) or error > .02:
        raise ValueError(f"The native contact voltage fit error is {error:.3%}. Use a finer contact mesh or smoother drive shapes.")
    fraction = contact.get("source_heat_fraction", .5)
    if not 0 <= fraction <= 1:
        raise ValueError("The heat fraction assigned to the source side must be between zero and one.")
    return IndependentContactHeat(contact["pair"], tuple(contact["source"]), tuple(contact["destination"]),
                                  fraction, axes, tuple(low), tuple(spans), resistance, power,
                                  np.asarray(coefficients), degrees, error)



def _edge_traces(mesh, xyz, potentials, contact):
    groups = [[group for face in contact[side] for group in mesh.bnd[face]] for side in ("source", "destination")]
    coords = [xyz[np.unique(np.concatenate([cells.ravel() for _, cells in side])), :2] for side in groups]
    tangent = int(np.argmax(np.ptp(coords[0], axis=0)))
    tolerance = 1e-10*np.ptp(coords[0][:, tangent])
    if (tolerance <= 0 or np.ptp(np.concatenate(coords)[:, 1-tangent]) > tolerance
            or np.intersect1d(*[np.concatenate([cells.ravel() for _, cells in side]) for side in groups]).size):
        raise ValueError("Electrical contact heating requires separate meshes on a coincident Cartesian edge.")
    traces = [[_trace(xyz, side, value, tangent, tolerance) for value in potentials] for side in groups]
    low, high = traces[0][0][0][0], traces[0][0][1][-1]
    if max(abs(traces[1][0][0][0]-low), abs(traces[1][0][1][-1]-high)) > tolerance:
        raise ValueError("Contact heating requires both traces to cover the same edge.")
    breaks = np.sort(np.clip(np.concatenate([side[0][1] for side in traces] + [np.asarray([low])]), low, high))
    breaks = breaks[np.r_[True, np.diff(breaks) > tolerance]]
    breaks[-1] = high
    return groups, tangent, traces, breaks



def profile(mesh, potential, contact, *, revolved=False, scheduled_edge=False, temperature=None):
    xyz = mesh.nodes*mesh.scale
    value = np.asarray(potential)
    if value.shape != (len(xyz),) or not np.isfinite(value).all() or mesh.sdim not in (2, 3):
        raise ValueError("Electrical contact heating requires a finite native potential.")
    law = contact.get("resistance_law")
    if law:
        temperature = np.asarray(temperature)
        if (scheduled_edge or temperature.shape != value.shape
                or not np.isfinite(temperature).all()):
            raise ValueError("Temperature-dependent joint resistance needs the native temperature on both sides.")
        inputs = np.stack((value, temperature))
    else:
        inputs = value[None, :]
    groups = [[group for face in contact[side] for group in mesh.bnd[face]] for side in ("source", "destination")]
    all_nodes = [np.unique(np.concatenate([cells.ravel() for _, cells in side])) for side in groups]
    if mesh.sdim == 3:
        return _surface_profile(xyz, groups, all_nodes, value, contact, temperature)
    _, tangent, per_side, breaks = _edge_traces(mesh, xyz, inputs, contact)
    traces = [side[0] for side in per_side]
    high = breaks[-1]
    left, widths = breaks[:-1], np.diff(breaks)
    resistance = contact.get("resistance_ohm_m2")
    if law:
        temperatures, resistances = np.asarray(law["samples"]).T
        source_temperature = per_side[0][1]

    def resistance_at(x):
        if not law:
            return resistance
        local = _value(source_temperature, x)
        if local.min() < temperatures[0]-1e-8 or local.max() > temperatures[-1]+1e-8:
            raise ValueError("The source-side temperature is outside the joint resistance table.")
        return np.interp(local, temperatures, resistances)

    def jump_at(x):
        return _value(traces[0], x)-_value(traces[1], x)

    def measure(x):
        if not revolved:
            return np.ones_like(x)
        radius = x if tangent == 0 else np.full_like(x, xyz[all_nodes[0][0], 0])
        return math.tau*radius

    if revolved and (np.any(xyz[np.concatenate(all_nodes), 0] < 0) or np.max(measure(breaks)) <= 0):
        raise ValueError("Contact heating requires a finite full-revolution contact area.")
    knots = np.r_[(left[:, None]+widths[:, None]*np.arange(16)/16).ravel(), high]
    # Constant resistance gives a quartic squared jump. For tabulated resistance,
    # integrate on the finer flux grid to resolve changes between law samples.
    if law:
        left, widths = knots[:-1], np.diff(knots)
    gauss, weights = np.polynomial.legendre.leggauss(3)
    points = left[:, None] + widths[:, None]*(gauss+1)/2
    measure_at_points = measure(points)
    local_jump = jump_at(points.ravel()).reshape(points.shape)
    local_r = np.broadcast_to(resistance_at(points.ravel()), (points.size,)).reshape(points.shape)
    current = local_jump/local_r
    power = float(widths @ ((local_jump*current*measure_at_points) @ weights)/2)
    area = float(widths @ (measure_at_points @ weights)/2)
    flux = jump_at(knots)**2/resistance_at(knots)
    edge_weights = np.broadcast_to(measure(knots), knots.shape)
    # The tabulated flux and the area weight both vary linearly between knots.
    sampled = float(np.diff(knots) @ (
        2*flux[:-1]*edge_weights[:-1] + flux[:-1]*edge_weights[1:]
        + flux[1:]*edge_weights[:-1] + 2*flux[1:]*edge_weights[1:])/6)
    if not np.isfinite(power) or not np.isfinite(sampled) or (power > 0 and sampled <= 0):
        raise ValueError("The contact Joule heat integral could not be recovered.")
    if sampled:
        flux *= power/sampled
    fraction = contact.get("source_heat_fraction", .5)
    if not 0 <= fraction <= 1:
        raise ValueError("The heat fraction assigned to the source side must be between zero and one.")
    shape = None
    if scheduled_edge and max(abs(flux-power/area)) > 1e-9 + 1e-5*power/area:
        shape = _scheduled_edge_profile(xyz, groups, tangent, resistance, power, knots, jump_at(knots))
    resistance_result = None
    if law:
        source_values = _value(source_temperature, knots)
        edge_resistance = resistance_at(knots)
        current_key = "current_A" if revolved else "current_A_per_m"
        resistance_result = dict(table=law["table"], temperature_range_K=[float(source_values.min()), float(source_values.max())],
            resistance_range_ohm_m2=[float(edge_resistance.min()), float(edge_resistance.max())],
            mean_ohm_m2=float(widths @ ((local_r*measure_at_points) @ weights)/(2*area)),
            **{current_key: float(widths @ ((current*measure_at_points) @ weights)/2)})
    return ContactHeat(contact["pair"], tangent, tuple(contact["source"]), tuple(contact["destination"]),
                       knots, flux, power, revolved, fraction, area, shape, resistance_result)
