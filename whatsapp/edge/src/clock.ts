export type Hint = { key: string; due: number };
export type Task = {
  action: "prepare" | "warm" | "due" | "status" | "inbound";
  data: Record<string, unknown>;
};

export function ticks(hints: Hint[], now: number): Task[] {
  const tasks: Task[] = [];
  for (const { key, due } of hints) {
    const remaining = due - now;
    if (remaining <= 3600 && remaining > 3540)
      tasks.push({ action: "prepare", data: { key } });
    if (remaining <= 120 && remaining > 60)
      tasks.push({ action: "warm", data: {} });
    if (remaining <= 0 && remaining > -600)
      tasks.push({ action: "due", data: { key } });
  }
  return tasks;
}
