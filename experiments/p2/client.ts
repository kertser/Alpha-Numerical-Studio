// Same-origin adapter for the manual local session. Keep credentials in this closure.
import type { Command, Evidence } from "./contracts";

type Session = { project: string; session: string; csrf: string };
type ArtifactRef = Pick<Evidence["source"], "run" | "project" | "artifact"> & { version: 1 };

async function post(route: string, body: object, bearer: string, csrf?: string) {
  const response = await fetch("/v1/" + route, {
    method: "POST",
    mode: "same-origin",
    credentials: "omit",
    cache: "no-store",
    redirect: "error",
    headers: {
      Authorization: "Bearer " + bearer,
      "Content-Type": "application/json",
      ...(csrf ? { "X-Studio-CSRF": csrf } : {}),
    },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw await response.json();
  return response;
}

export async function connect(launchSecret: string) {
  const auth: Session = await (await post("session", {}, launchSecret)).json();
  return {
    project: auth.project,
    async command(command: Command): Promise<unknown> {
      return (await post("command", command, auth.session, auth.csrf)).json();
    },
    async artifact(ref: ArtifactRef): Promise<ArrayBuffer> {
      return (await post("artifact", ref, auth.session, auth.csrf)).arrayBuffer();
    },
  };
}
