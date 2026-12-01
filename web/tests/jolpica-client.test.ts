import assert from "node:assert/strict";
import test from "node:test";
import { getConstructorStandings, getDriverCareer } from "../lib/jolpica";

test("stats sync can fetch standings when Jolpica requires an identifiable client", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (_url, init) => {
    const userAgent = new Headers(init?.headers).get("User-Agent");
    if (!userAgent) return new Response(null, { status: 403 });
    return Response.json({
      MRData: {
        StandingsTable: {
          StandingsLists: [{
            ConstructorStandings: [{
              position: "1",
              points: "100",
              wins: "2",
              Constructor: { constructorId: "ferrari", name: "Ferrari" },
            }],
          }],
        },
      },
    });
  };

  try {
    const standings = await getConstructorStandings("current");
    assert.equal(standings.live, true);
    assert.equal(standings.data[0]?.constructorId, "ferrari");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("career totals recover when a Russell results request loses its connection", async (t) => {
  const totals = new Map([
    ["results/", "153"],
    ["results/1/", "5"],
    ["results/2/", "8"],
    ["results/3/", "11"],
    ["qualifying/1/", "7"],
    ["fastest/1/results/", "10"],
  ]);
  let connectionDropped = false;
  t.mock.method(globalThis, "fetch", async (url: string) => {
    const path = new URL(url).pathname.replace("/ergast/f1/drivers/russell/", "");
    if (path === "results/2/" && !connectionDropped) {
      connectionDropped = true;
      throw new TypeError("fetch failed", { cause: new Error("connection reset") });
    }
    return Response.json({ MRData: { total: totals.get(path) } });
  });

  assert.deepEqual(await getDriverCareer("russell"), {
    live: true,
    data: { races: 153, wins: 5, podiums: 24, poles: 7, fastestLaps: 10 },
  });
});

test("Jolpica waits for Retry-After before requesting a rate-limited endpoint again", async (t) => {
  let rateLimitedAt: number | undefined;
  let retryDelay = 0;
  t.mock.method(globalThis, "fetch", async () => {
    if (rateLimitedAt === undefined) {
      rateLimitedAt = performance.now();
      return new Response(null, { status: 429, headers: { "Retry-After": "2" } });
    }
    if (retryDelay === 0) retryDelay = performance.now() - rateLimitedAt;
    return Response.json({ MRData: { total: "1" } });
  });

  assert.equal((await getDriverCareer("russell")).live, true);
  assert.ok(retryDelay >= 2000, `Retried the endpoint after ${retryDelay} ms`);
});

test("a permanent career fetch failure reports the request and HTTP status", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => new Response(null, { status: 404 }));

  const result = await getDriverCareer("russell");

  assert.equal(result.live, false);
  assert.match(String("error" in result ? result.error : undefined), /drivers\/russell\/results\/.*HTTP 404/);
  assert.equal(fetch.mock.callCount(), 1);
});
