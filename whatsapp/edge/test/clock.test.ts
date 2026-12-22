import { expect, it } from "vitest";
import { ticks } from "../src/clock";
it("only schedules matching windows", () => {
  const hints = [{ key: "a", due: 10000 }];
  expect(ticks([], 6400)).toEqual([]);
  expect(ticks(hints, 6400)[0].action).toBe("prepare");
  expect(ticks(hints, 9880)[0].action).toBe("warm");
  expect(ticks(hints, 10000)[0].action).toBe("due");
  expect(ticks(hints, 10600)).toEqual([]);
});
