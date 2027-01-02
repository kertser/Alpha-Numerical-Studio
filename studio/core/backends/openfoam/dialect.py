"""Case and launcher conventions for the tested OpenFOAM distribution families."""
from dataclasses import dataclass

from . import dicts

RANS_MODELS = {
    "k_epsilon": ("kEpsilon", ("k", "epsilon")),
    "k_omega_sst": ("kOmegaSST", ("k", "omega")),
    "rng_k_epsilon": ("RNGkEpsilon", ("k", "epsilon")),
    "realizable_k_epsilon": ("realizableKE", ("k", "epsilon")),
    "spalart_allmaras": ("SpalartAllmaras", ("nuTilda",)),
}


@dataclass(frozen=True)
class FoamDialect:
    family: str

    @property
    def modular(self):
        return self.family == "Foundation"

    def command(self, plan):
        if self.modular and plan.physics == "spf":
            return "foamRun"
        return plan.app

    def steady_relaxation(self, plan):
        if plan.relaxation is not None:
            return plan.relaxation
        if self.modular and plan.turbulence == "k_omega_sst":
            # The Re=40,000 channel with hydraulic inlet lengths oscillates
            # at 0.7. A factor of 0.48 converged at the same residual target.
            return 0.48 if plan.turb_length_rule == "hydraulic" else 0.7
        return 0.9

    def control(self, plan):
        if self.modular and plan.physics == "spf":
            module = "incompressibleVoF" if getattr(plan, "tank", None) else "incompressibleFluid"
            return f"application     foamRun;\nsolver          {module};\n"
        return f"application     {plan.app};\n"

    def transport(self, plan):
        """Additional dictionaries for Foundation's incompressibleFluid module."""
        model = RANS_MODELS[plan.turbulence][0] if plan.turbulence else None
        physical = dicts.header("dictionary", "physicalProperties", "constant")
        physical += f"viscosityModel  constant;\nnu              {plan.mu / plan.rho:.15g};\n"
        momentum = dicts.header("dictionary", "momentumTransport", "constant")
        if model:
            momentum += f"simulationType RAS;\nRAS\n{{\n    model {model};\n    turbulence on;\n    viscosityModel Newtonian;\n}}\n"
        else:
            momentum += "simulationType laminar;\n"
        return {"physicalProperties": physical, "momentumTransport": momentum}

    def heat_source(self, plan):
        body = ""
        for domain, power_density in sorted(plan.sources.items()):
            if power_density:
                rate = power_density / (plan.rho * plan.cp)
                body += (f"heatSource_dom{domain}\n{{\n    type semiImplicitSource;\n"
                         f"    cellZone dom{domain};\n    volumeMode specific;\n"
                         f"    sources\n    {{\n        T {{ explicit {rate:.15g}; implicit 0; }}\n    }}\n}}\n")
        return dicts.header("dictionary", "fvModels", "constant") + body if body else None


OPENCFD = FoamDialect("OpenCFD")
FOUNDATION = FoamDialect("Foundation")
