from unittest.mock import Mock

import pytest

from studio.core.solver_manager import Installation
from studio.engineering.contracts import Error
from tools import manager_solvers


def test_manager_selects_openfoam_versions_and_mpi_independently(monkeypatch):
    monkeypatch.setattr(manager_solvers.solvers, "DISTRIBUTIONS", [])
    manager = Mock()
    manager.configuration.return_value = {"profiles": {}, "active": {}, "previous": {}}
    manager.inventory.return_value = [
        Installation("openfoam", "host-managed", "/opt/openfoam13", "13", capabilities={"execution": "linux"}),
        Installation("openfoam", "host-managed", "/opt/openfoam14", "14", capabilities={"execution": "linux"}),
            Installation("openfoam", "host-managed", "/opt/openfoam2606", "v2606",
                         capabilities={"execution": "linux", "dialect": "OpenCFD"}),
        Installation("mpi", "host-managed", "/usr/bin/mpiexec"),
    ]
    manager.health.return_value = {"status": "ok"}
    inventory = manager_solvers.execute(manager, {"workstation": "lab"})["inventory"]
    for row in inventory:
        checked = manager_solvers.execute(manager, {
            "workstation": "lab", "selection": row["id"], "operation": "Check",
        })
        manager.health.assert_called_once_with(row["solver"], path=row["path"])
        assert next(item for item in checked["inventory"] if item["id"] == row["id"])["check"] == {"status": "ok"}
        manager.health.reset_mock()
    assert inventory[0]["compatible"]
    assert inventory[1]["compatible"]
    assert not inventory[2]["compatible"]
    with pytest.raises(Error):
        manager_solvers.execute(manager, {
            "workstation": "other", "selection": inventory[0]["id"], "operation": "Check",
        })
    with pytest.raises(Error):
        manager_solvers.execute(manager, {
            "workstation": "lab", "selection": inventory[2]["id"], "operation": "Use for new studies",
        })
    manager.health.assert_not_called()
    manager.activate.assert_not_called()
    manager.install.assert_not_called()
