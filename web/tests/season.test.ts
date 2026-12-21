import assert from "node:assert/strict";
import test from "node:test";
import { drivers, races, teams } from "../lib/data";
import { getNextRaceSnapshot } from "../lib/chatbot/data";

test("2027 calendar and lineup are complete", () => {
  const calendar = races.filter(r => r.season === 2027);
  assert.deepEqual(calendar.map(r => r.round), Array.from({ length: 24 }, (_, i) => i + 1));
  assert.equal(calendar[21].date, "2027-11-20");
  assert.equal(calendar[23].date, "2027-12-12");
  assert.equal(drivers.length, 22);
  assert.deepEqual(teams.find(t => t.id === "haas")?.drivers, ["BEA", "CAM"]);
  assert.equal(drivers.find(d => d.code === "CAM")?.team, "haas");
});

test("next race crosses seasons even when the API is empty", async () => {
  const race = await getNextRaceSnapshot(new Date("2026-12-07T00:00:00Z"),
    async () => ({ live: false, data: [] }));
  assert.equal(race?.name, "Bahrain Grand Prix");
  assert.equal(race?.qualifyingDate, "2027-03-13");
});
