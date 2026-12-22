import { it, expect, vi } from "vitest";
import worker, { webhook, forward, sign } from "../src/index";

it("returns the Meta challenge only with a matching token", async () => {
  const env: any = { VERIFY_TOKEN: "verify" };
  const path =
    "https://example.org/webhook?hub.mode=subscribe&hub.challenge=123&hub.verify_token=";
  expect((await webhook(new Request(path + "wrong"), env)).status).toBe(403);
  expect(await (await webhook(new Request(path + "verify"), env)).text()).toBe(
    "123",
  );
});
it("blocks due tasks when STOP is uncertain", async () => {
  const env: any = { HINTS: { get: vi.fn(async () => "1") } };
  await expect(forward({ action: "due", data: {} }, env)).rejects.toThrow(
    "STOP",
  );
});
it("verifies a signed hint update and stores only key and time", async () => {
  const key = "a".repeat(32);
  const env: any = { SIGNING_KEY: key, HINTS: { put: vi.fn() } };
  const body = JSON.stringify([
    { key: crypto.randomUUID(), due: 200, extra: "ignored" },
  ]);
  const stamp = String(Math.floor(Date.now() / 1000));
  const nonce = crypto.randomUUID();
  const headers = {
    "x-time": stamp,
    "x-nonce": nonce,
    "x-signature": await sign(
      key,
      "/hints." + stamp + "." + nonce + "." + body,
    ),
  };
  const request = new Request("https://example.org/hints", {
    method: "POST",
    body,
    headers,
  });
  expect((await worker.fetch(request, env)).status).toBe(200);
  expect(env.HINTS.put.mock.calls[0][1]).not.toContain("extra");
});
