/**
 * sync-stats — fetches all driver/team stats from Jolpica ONCE and writes them to
 * web/public/data/stats.json. Run by the scheduled GitHub Action (and manually via
 * `npm run sync-stats`). Requests are throttled + retried inside lib/jolpica; this
 * script fails (non-zero exit) without writing if any critical fetch fails, so a
 * partial/broken file is never produced.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import {
  getConstructorStandings,
  getDriverStandings,
  getSeasonStats,
  getDriverCareer,
} from "../lib/jolpica";
import type { DriverCareer } from "../lib/types";
import type { StatsFile } from "../lib/stats";

const OUT = resolve(process.cwd(), "public/data/stats.json");
const SEASON = "current";
const CAREER_FIELDS = ["races", "wins", "podiums", "poles", "fastestLaps"] as const;

function readPreviousStats(): StatsFile | undefined {
  try {
    return JSON.parse(readFileSync(OUT, "utf8")) as StatsFile;
  } catch {
    return undefined;
  }
}

function updateCareerFromSeason(
  career: DriverCareer | undefined,
  previousSeason: DriverCareer | undefined,
  currentSeason: DriverCareer | undefined
): DriverCareer | undefined {
  if (!career || !previousSeason || !currentSeason) return undefined;

  // Replace the contribution from this season. The historical totals stay in the
  // snapshot, so rerunning the same refresh cannot double-count a race.
  const updated = { ...career };
  for (const field of CAREER_FIELDS) {
    const previous = previousSeason[field];
    const current = currentSeason[field];
    const total = career[field];
    if (![previous, current, total].every(Number.isSafeInteger) ||
        previous < 0 || current < previous || total < previous) return undefined;
    updated[field] = total - previous + current;
  }
  return updated;
}

async function main() {
  const season = new Date().getUTCFullYear().toString();
  const previous = readPreviousStats();
  const previousDrivers = previous?.season === season && Array.isArray(previous.drivers)
    ? new Map(previous.drivers.map((d) => [d.driverId, d.code]))
    : new Map<string, string>();

  console.log("[sync-stats] constructor standings…");
  const { data: constructors, live: cLive } = await getConstructorStandings(SEASON);
  console.log("[sync-stats] driver standings…");
  const { data: drivers, live: dLive } = await getDriverStandings(SEASON);
  console.log("[sync-stats] season stats…");
  const { data: seasonStats, live: sLive } = await getSeasonStats(SEASON);

  if (!cLive || !dLive || !sLive || !constructors.length || !drivers.length) {
    throw new Error(
      `standings/season fetch failed or empty — aborting without write ` +
      `(constructors: live=${cLive}, count=${constructors.length}; ` +
      `drivers: live=${dLive}, count=${drivers.length}; ` +
      `season: live=${sLive}, count=${Object.keys(seasonStats).length})`
    );
  }

  console.log(`[sync-stats] career totals for ${drivers.length} drivers…`);
  const career: Record<string, DriverCareer> = {};
  for (const d of drivers) {
    if (!d.code) continue;
    const refreshed = previousDrivers.get(d.driverId) === d.code
      ? updateCareerFromSeason(previous?.career?.[d.code], previous?.seasonStats?.[d.code], seasonStats[d.code])
      : undefined;
    let data = refreshed;
    if (!data) {
      const result = await getDriverCareer(d.driverId);
      if (!result.live) {
        const reason = result.error instanceof Error ? result.error.message : String(result.error);
        throw new Error(`career fetch failed for ${d.driverId}: ${reason}`);
      }
      data = result.data;
    }
    career[d.code] = data;
    const source = refreshed ? "season results" : "career API";
    console.log(`  ${d.code} (${d.driverId}): ${data.races} races, ${data.wins} wins [${source}]`);
  }

  const payload = {
    updatedAt: new Date().toISOString(),
    season,
    constructors,
    drivers,
    seasonStats,
    career,
  };

  writeFileSync(OUT, JSON.stringify(payload, null, 2) + "\n");
  console.log(`[sync-stats] wrote ${OUT} — ${constructors.length} teams, ${drivers.length} drivers.`);
}

main().catch((err: unknown) => {
  console.error("[sync-stats] FAILED:", err instanceof Error ? err.message : err);
  process.exit(1);
});
