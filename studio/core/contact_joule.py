"""Recover stationary contact dissipation from the two native section potential traces."""
from dataclasses import dataclass
import hashlib
import math

import numpy as np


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

    def record(self):
        return dict(pair=self.pair, tangent=self.tangent, source=self.source, destination=self.destination,
                    coordinates_m=self.coordinates.tolist(), flux_density_W_m2=self.flux_density.tolist(),
                    source_fraction=self.source_fraction,
                    **({"power_W": self.power, "revolved": True} if self.revolved else {"power_W_per_m": self.power}))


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


def profile(mesh, potential, contact, *, revolved=False):
    xyz = mesh.nodes*mesh.scale
    value = np.asarray(potential)
    if value.shape != (len(xyz),) or not np.isfinite(value).all() or mesh.sdim != 2:
        raise ValueError("Electrical contact heating requires a finite native 2D potential.")
    groups = [[group for face in contact[side] for group in mesh.bnd[face]] for side in ("source", "destination")]
    all_nodes = [np.unique(np.concatenate([cells.ravel() for _, cells in side])) for side in groups]
    coords = [xyz[nodes, :2] for nodes in all_nodes]
    tangent = int(np.argmax(np.ptp(coords[0], axis=0)))
    tolerance = 1e-10*np.ptp(coords[0][:, tangent])
    normal = 1-tangent
    if (tolerance <= 0 or np.ptp(np.concatenate(coords)[:, normal]) > tolerance
            or np.intersect1d(*all_nodes).size):
        raise ValueError("Electrical contact heating requires separate meshes on a coincident Cartesian edge.")
    traces = [_trace(xyz, side, value, tangent, tolerance) for side in groups]
    low, high = traces[0][0][0], traces[0][1][-1]
    if max(abs(traces[1][0][0]-low), abs(traces[1][1][-1]-high)) > tolerance:
        raise ValueError("Electrical contact heating requires both traces to cover the same edge.")
    breaks = np.sort(np.clip(np.concatenate([ends for _, ends, _ in traces] + [np.asarray([low])]), low, high))
    breaks = breaks[np.r_[True, np.diff(breaks) > tolerance]]
    breaks[-1] = high
    left, widths = breaks[:-1], np.diff(breaks)
    resistance = contact["resistance_ohm_m2"]

    def density(x):
        flat = np.asarray(x).ravel()
        jump = _value(traces[0], flat)-_value(traces[1], flat)
        return (jump**2/resistance).reshape(np.shape(x))

    def measure(x):
        if not revolved:
            return np.ones_like(x)
        radius = x if tangent == 0 else coords[0][0, 0]
        return math.tau*radius

    if revolved and (np.any(np.concatenate(coords)[:, 0] < 0) or np.max(measure(breaks)) <= 0):
        raise ValueError("Contact heating requires a finite full-revolution contact area.")
    # The squared jump is quartic between trace endpoints. The revolved
    # area contributes at most one additional power of the edge coordinate.
    gauss, weights = np.polynomial.legendre.leggauss(3)
    points = left[:, None] + widths[:, None]*(gauss+1)/2
    power = float(widths @ ((density(points)*measure(points)) @ weights)/2)
    knots = np.r_[(left[:, None]+widths[:, None]*np.arange(16)/16).ravel(), high]
    flux = density(knots)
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
    return ContactHeat(contact["pair"], tangent, tuple(contact["source"]), tuple(contact["destination"]),
                       knots, flux, power, revolved, fraction)
