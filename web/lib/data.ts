// Static data loaders (lookup tables + offline fallback for the live Jolpica calls).
import teamsData from "@/public/data/teams.json";
import driversData from "@/public/data/drivers.json";
import calendar from "@/public/data/calendar.json";
import lineup from "@/public/data/lineup.json";
import racesData from "@/public/data/races.json";
import type { Team, Driver, Race } from "./types";

export const teams: Team[] = teamsData as Team[];
export const drivers: Driver[] = driversData as Driver[];
export const lineupSeason = lineup.season;
export const calendarSeason = calendar[0].season;
interface CalendarEvent {
  season: number;
  round: number;
  race_name: string;
  circuit_name: string;
  country: string;
  locality: string;
  date: string;
  local_date?: string | null;
  qualifying_start_at: string;
  race_start_at: string;
  sprint_start_at?: string | null;
  schedule_source: string;
}

export const seasonRaces = calendar.map((event: CalendarEvent) => ({
  season: event.season,
  round: event.round,
  name: event.race_name,
  circuit: event.circuit_name,
  country: event.country,
  locality: event.locality,
  date: event.local_date ?? event.date,
  qualifyingDate: event.qualifying_start_at.slice(0, 10),
  raceStart: event.race_start_at,
  sprint: Boolean(event.sprint_start_at),
  source: event.schedule_source,
}));
export const races: Race[] = [
  ...racesData.filter(r => r.season !== calendarSeason),
  ...seasonRaces,
];

export function getTeam(id: string): Team | undefined {
  return teams.find((t) => t.id === id);
}
export function getDriverByCode(code: string): Driver | undefined {
  return drivers.find((d) => d.code === code);
}
export function getDriversForTeam(teamId: string): Driver[] {
  return drivers.filter((d) => d.team === teamId);
}
export function teamColor(teamId: string): string {
  return getTeam(teamId)?.color ?? "#888888";
}

// Short display name (matches the Canva labels): drops the "F1 Team" suffix and
// spells out Racing Bulls.
export function shortTeamName(t: Team): string {
  if (t.id === "rb") return "Racing Bulls";
  return t.name.replace(/\s*F1 Team$/i, "");
}
