import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import test from "node:test";

test("the weekly sync updates career totals even when career endpoints are rate limited", (t) => {
  const cwd = mkdtempSync(join(tmpdir(), "f1-sync-test-"));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  const dataDir = join(cwd, "public", "data");
  mkdirSync(dataDir, { recursive: true });
  const snapshot = join(dataDir, "stats.json");
  writeFileSync(snapshot, JSON.stringify({
    season: String(new Date().getUTCFullYear()),
    drivers: [{ driverId: "russell", code: "RUS" }],
    seasonStats: { RUS: { races: 1, wins: 0, podiums: 0, poles: 0, fastestLaps: 0 } },
    career: { RUS: { races: 172, wins: 8, podiums: 32, poles: 19, fastestLaps: 13 } },
  }));

  const mockApi = `
    const Driver = { driverId: "russell", code: "RUS", givenName: "George", familyName: "Russell" };
    const Constructor = { constructorId: "mercedes", name: "Mercedes" };
    globalThis.fetch = async (url) => {
      const path = new URL(url).pathname;
      if (path.includes("/drivers/")) return new Response(null, { status: 429 });
      const tables = {
        "/ergast/f1/current/constructorstandings/": { StandingsTable: { StandingsLists: [{
          ConstructorStandings: [{ position: "1", points: "25", wins: "1", Constructor }],
        }] } },
        "/ergast/f1/current/driverstandings/": { StandingsTable: { StandingsLists: [{
          DriverStandings: [{ position: "1", points: "25", wins: "1", Driver, Constructors: [Constructor] }],
        }] } },
        "/ergast/f1/current/results/": { total: "2", RaceTable: { Races: [
          { Results: [{ Driver, position: "10" }] },
          { Results: [{ Driver, position: "1", FastestLap: { rank: "1" } }] },
        ] } },
        "/ergast/f1/current/qualifying/1/": { RaceTable: { Races: [
          { QualifyingResults: [{ Driver }] },
        ] } },
      };
      if (!(path in tables)) throw new Error("Unexpected Jolpica request: " + path);
      return Response.json({ MRData: tables[path] });
    };
  `;
  const run = spawnSync(process.execPath, [
    "--import", pathToFileURL(resolve("node_modules/tsx/dist/loader.mjs")).href,
    "--import", `data:text/javascript,${encodeURIComponent(mockApi)}`,
    resolve("scripts/sync-stats.ts"),
  ], { cwd, env: { ...process.env, TSX_TSCONFIG_PATH: resolve("tsconfig.json") }, encoding: "utf8", timeout: 30_000 });

  assert.equal(run.status, 0, run.error?.message ?? run.stderr);
  const stats = JSON.parse(readFileSync(snapshot, "utf8"));
  assert.deepEqual(stats.career.RUS, { races: 173, wins: 9, podiums: 33, poles: 20, fastestLaps: 14 });
});
