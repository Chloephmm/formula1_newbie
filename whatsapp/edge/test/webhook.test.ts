import { it, expect, vi } from "vitest";
import { webhook, sign, forward } from "../src/index";
const env: any = {
  ACCOUNT_ID: "123",
  PHONE_ID: "1",
  OWNER: "+14165550123",
  APP_SECRET: "secret",
  VERIFY_TOKEN: "verify",
  SIGNING_KEY: "x".repeat(32),
  SERVICE_URL: "https://example.org",
  QUEUE: { send: vi.fn() },
  HINTS: { delete: vi.fn(), put: vi.fn(), get: vi.fn() },
};
const db = { stop: vi.fn(), known: vi.fn(async () => false) };
async function request(signature?: string) {
  const entry = (from: string, text: string) => ({
    id: "123",
    changes: [
      {
        field: "messages",
        value: {
          metadata: { phone_number_id: "1" },
          messages: [
            {
              from,
              id: "a" + text,
              type: "text",
              timestamp: "1800000000",
              text: { body: text },
            },
          ],
        },
      },
    ],
  });
  const body = JSON.stringify({
    object: "whatsapp_business_account",
    entry: [
      entry("14165550124", "HELP"),
      entry("14165550123", "HELP"),
      entry("14165550123", "STOP"),
    ],
  });
  return new Request("https://example.org/webhook", {
    method: "POST",
    body,
    headers: {
      "x-hub-signature-256":
        "sha256=" + (signature ?? (await sign(env.APP_SECRET, body))),
    },
  });
}
it("rejects invalid signatures and persists STOP before enqueue", async () => {
  expect((await webhook(await request("wrong"), env, db)).status).toBe(401);
  expect(db.stop).not.toHaveBeenCalled();
  expect((await webhook(await request(), env, db)).status).toBe(200);
  expect(db.stop).toHaveBeenCalledTimes(1);
  expect(env.QUEUE.send).toHaveBeenCalledTimes(1);
  expect(db.stop.mock.invocationCallOrder[0]).toBeLessThan(
    env.QUEUE.send.mock.invocationCallOrder[0],
  );
});
it("retries persistence and queue failures", async () => {
  db.stop.mockRejectedValueOnce(Error());
  expect((await webhook(await request(), env, db)).status).toBe(503);
  expect(env.HINTS.put).toHaveBeenCalledWith("stop-uncertain", "1");
  env.QUEUE.send.mockRejectedValueOnce(Error());
  expect((await webhook(await request(), env, db)).status).toBe(503);
});
it("rejects loading pages", async () => {
  vi.stubGlobal("fetch", async () => new Response("<html>Loading</html>"));
  await expect(forward({ action: "warm", data: {} }, env)).rejects.toThrow();
  vi.unstubAllGlobals();
});
