import http.client
import json
import subprocess
import sys
import threading
from contextlib import contextmanager

import pytest

from experiments.p2.test_commands import Client
from studio.engineering.contracts import Error, Event
from studio.engineering.local import Loopback
from studio.engineering.service import Service


@contextmanager
def server_for(service):
    with Loopback(service) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def post(server, token, payload, route="command", **headers):
    connection = http.client.HTTPConnection(server.authority, timeout=20)
    defaults = {"Origin": server.origin, "Content-Type": "application/json", "Authorization": "Bearer "+token}
    connection.request("POST", "/v1/"+route, json.dumps(payload), {**defaults, **headers})
    response = connection.getresponse()
    assert response.getheader("Set-Cookie") is None and response.getheader("Access-Control-Allow-Origin") is None
    assert response.getheader("Cache-Control") == "no-store"
    body = response.read()
    connection.close()
    return response.status, json.loads(body)


def test_host_origin_session_and_scope(tmp_path):
    with Service.create(tmp_path/"p") as service, server_for(service) as server:
        token = server.invite()
        for headers in [{"Origin": "null"}, {"Origin": server.origin+"1"}, {"Host": "localhost"},
                        {"Sec-Fetch-Site": "cross-site"}, {"Authorization": "", "Cookie": f"session={token}"}]:
            assert post(server, token, {}, "session", **headers)[0] == 403
        status, auth = post(server, token, {}, "session")
        assert status == 200
        assert post(server, token, {}, "session")[0] == 403
        expired = server.invite()
        server.invites[expired] = (0, service.execute)
        assert post(server, expired, {}, "session")[0] == 403
        snapshot = dict(version=1, project=service.project, op="snapshot")
        assert post(server, auth["session"], snapshot)[0] == 403
        assert post(server, auth["session"], snapshot, Cookie="csrf="+auth["csrf"])[0] == 403
        send = lambda payload, route="command": post(server, auth["session"], payload, route,
                                                      **{"X-Studio-CSRF": auth["csrf"]})
        assert send(snapshot) == (200, service.execute(snapshot))
        assert send(dict(snapshot, actor="owner"))[0] == 400
        assert send(dict(snapshot, op="shell"))[0] == 400
        assert send({"body": "X"*66000})[0] == 413
        grant = service.grant(1)
        _, agent = post(server, server.invite(grant), {}, "session")
        status, reduced = post(server, agent["session"], snapshot, **{"X-Studio-CSRF": agent["csrf"]})
        assert status == 200 and "runs" not in reduced
        assert post(server, agent["session"], snapshot, "artifact", **{"X-Studio-CSRF": agent["csrf"]})[0] == 403
        service.revoke(grant)
        assert post(server, agent["session"], snapshot, **{"X-Studio-CSRF": agent["csrf"]})[0] == 403
        with server_for(service) as other:
            assert post(other, auth["session"], snapshot, **{"X-Studio-CSRF": auth["csrf"]})[0] == 403
        server.sessions[auth["session"]] = (0, service.execute, auth["csrf"])
        assert send(snapshot)[0] == 403


def test_cli_python_and_http_agree(tmp_path):
    root = tmp_path/"project"
    with Service.create(root) as service, server_for(service) as server:
        client = Client(service)
        _, auth = post(server, server.invite(), {}, "session")
        change = client.set("25[degC]")
        request = dict(version=1, project=service.project, base=1, op="preview", changes=[change])
        expected = service.execute(request)
        assert post(server, auth["session"], request, **{"X-Studio-CSRF": auth["csrf"]}) == (200, expected)
    proc = subprocess.run([sys.executable, "-m", "studio.engineering", str(root)],
                          input=json.dumps(request)+"\n", text=True, capture_output=True, check=True, timeout=30)
    assert json.loads(proc.stdout.splitlines()[1]) == expected
    with Service(root) as service, server_for(service) as server:
        _, auth = post(server, server.invite(), {}, "session")
        change = dict(request, op="commit", plan=expected["plan"], key="manual")
        result, reply = post(server, auth["session"], change, **{"X-Studio-CSRF": auth["csrf"]})
        assert result == 200 and reply == service.execute(change) and reply["revision"] == 2
        assert post(server, auth["session"], dict(change, key="stale"), **{"X-Studio-CSRF": auth["csrf"]})[0] == 409
        c = Client(service)
        assert c.call("revision", revision=1)["historical"]
        assert c.call("revision", revision=2)["decision"]["diff"]["plan"] == expected["plan"]
        for event in c.call("events", after=0)["events"]:
            Event.model_validate(event)
        info = c.call("preflight", base=2)
        assert info["capabilities"]["ec"][0]["status"] == "partly qualified"
        assert info["capabilities"]["ht"][0]["status"] == "qualified"


def test_expired_grant_and_stale_proposal(tmp_path):
    with Service.create(tmp_path/"project") as service:
        c = Client(service)
        grant = service.grant(1)
        agent = Client(service, service.agent(grant))
        proposal = agent.apply([agent.set("315[K]")], op="propose")
        with service.tx() as db:
            db.execute("UPDATE grants SET expires=0")
        with pytest.raises(Error, match="forbidden"):
            agent.call("snapshot")
        c.apply([c.set("310[K]")])
        with pytest.raises(Error, match="stale"):
            c.call("adopt", key="human", base=1, plan=proposal["plan"], proposal=proposal["proposal"])
        assert c.call("snapshot")["inputs"]["T0"]["si"] == 310
