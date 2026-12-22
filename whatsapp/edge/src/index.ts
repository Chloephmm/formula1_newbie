import { neon } from "@neondatabase/serverless";
import { ticks, type Hint, type Task } from "./clock";

interface Env {
  ACCOUNT_ID: string;
  PHONE_ID: string;
  OWNER: string;
  APP_SECRET: string;
  VERIFY_TOKEN: string;
  SIGNING_KEY: string;
  SERVICE_URL: string;
  JOB_URL?: string;
  JOB_SIGNING_KEY?: string;
  STOP_DATABASE_URL: string;
  HINTS: KVNamespace;
  QUEUE: Queue<Task>;
}
interface DB {
  stop(id: string, at: number): Promise<unknown>;
  known(id: string): Promise<boolean>;
}
interface EventValue {
  metadata?: { phone_number_id: string };
  messages?: {
    from: string;
    id: string;
    type: string;
    timestamp: string;
    text?: { body: string };
  }[];
  statuses?: { id: string; status: string; recipient_id: string }[];
}
interface Events {
  object: string;
  entry?: { id: string; changes?: { field: string; value: EventValue }[] }[];
}
const bytes = new TextEncoder();
export async function sign(key: string, text: string) {
  const secret = await crypto.subtle.importKey(
    "raw",
    bytes.encode(key),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const result = await crypto.subtle.sign("HMAC", secret, bytes.encode(text));
  return Array.from(new Uint8Array(result), (x) =>
    x.toString(16).padStart(2, "0"),
  ).join("");
}
function equal(a: string, b: string) {
  if (!a || !b || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}
function database(env: Env): DB {
  const sql = neon(env.STOP_DATABASE_URL);
  return {
    stop: async (id, at) =>
      Boolean(
        (await sql`SELECT stop_owner(${id},to_timestamp(${at})) AS changed`)[0]
          .changed,
      ),
    known: async (id) =>
      Boolean((await sql`SELECT known_delivery(${id}) AS known`)[0].known),
  };
}
const reply = (status: number) => new Response(null, { status });
export async function webhook(request: Request, env: Env, connection?: DB) {
  const params = new URL(request.url).searchParams;
  if (request.method === "GET") {
    if (
      params.get("hub.mode") !== "subscribe" ||
      !equal(params.get("hub.verify_token") ?? "", env.VERIFY_TOKEN)
    )
      return reply(403);
    return new Response(params.get("hub.challenge"), {
      headers: { "Content-Type": "text/plain" },
    });
  }
  if (request.method !== "POST") return reply(405);
  const raw = await request.text();
  if (
    !env.APP_SECRET ||
    !equal(
      request.headers.get("x-hub-signature-256") ?? "",
      "sha256=" + (await sign(env.APP_SECRET, raw)),
    )
  )
    return reply(401);
  let payload: Events;
  try {
    payload = JSON.parse(raw);
  } catch {
    return reply(400);
  }
  if (payload?.object !== "whatsapp_business_account") return reply(200);
  const pending: Task[] = [];
  const statuses: { mid: string; state: string }[] = [];
  try {
    const db = connection ?? database(env);
    for (const entry of payload.entry ?? []) {
      if (entry.id !== env.ACCOUNT_ID) continue;
      for (const { field, value } of entry.changes ?? []) {
        if (
          field !== "messages" ||
          value?.metadata?.phone_number_id !== env.PHONE_ID
        )
          continue;
        for (const m of value.messages ?? []) {
          const text = m.text?.body?.trim();
          const at = Number(m.timestamp);
          if (
            !m.from ||
            "+" + m.from !== env.OWNER ||
            m.type !== "text" ||
            !m.id ||
            !text ||
            !Number.isSafeInteger(at) ||
            at <= 0
          )
            continue;
          if (text.toUpperCase() === "STOP") {
            try {
              const changed = await db.stop(m.id, at);
              if (changed !== false) await env.HINTS.delete("due");
            } catch {
              // Keep a nonpersonal interlock until an operator confirms STOP in Neon.
              await env.HINTS.put("stop-uncertain", "1");
              return reply(503);
            }
          } else
            pending.push({
              action: "inbound",
              data: {
                mid: m.id,
                text: text.length > 500 ? "HELP" : text,
                at,
                sender: env.OWNER,
              },
            });
        }
        for (const s of value.statuses ?? []) {
          if (
            "+" + s.recipient_id === env.OWNER &&
            s.id &&
            ["sent", "delivered", "read", "failed"].includes(s.status)
          )
            statuses.push({ mid: s.id, state: s.status });
        }
      }
    }
    for (const data of statuses)
      if (await db.known(data.mid)) pending.push({ action: "status", data });
    for (const event of pending) await env.QUEUE.send(event);
    return reply(200);
  } catch {
    return reply(503);
  }
}

async function hints(req: Request, env: Env) {
  if (req.method !== "POST") return reply(405);
  const raw = await req.text();
  const stamp = req.headers.get("x-time"),
    nonce = req.headers.get("x-nonce");
  if (
    !stamp ||
    !nonce ||
    !/^\d+$/.test(stamp) ||
    Math.abs(Date.now() / 1000 - Number(stamp)) > 150 ||
    env.SIGNING_KEY.length < 32
  )
    return reply(401);
  const signature = await sign(
    env.SIGNING_KEY,
    "/hints." + stamp + "." + nonce + "." + raw,
  );
  if (!equal(req.headers.get("x-signature") ?? "", signature))
    return reply(401);
  const parsed = JSON.parse(raw) as Hint[];
  if (
    !Array.isArray(parsed) ||
    parsed.length > 60 ||
    !parsed.every(
      (h) => /^[a-f0-9-]{36}$/.test(h.key) && Number.isSafeInteger(h.due),
    )
  )
    return reply(400);
  await env.HINTS.put(
    "due",
    JSON.stringify(parsed.map(({ key, due }) => ({ key, due }))),
    { expirationTtl: 15 * 86400 },
  );
  return reply(200);
}

export async function forward(task: Task, env: Env) {
  if (task.action !== "status" && (await env.HINTS.get("stop-uncertain")))
    throw Error("STOP requires review");
  const job = task.action === "prepare";
  const base = job ? env.JOB_URL : env.SERVICE_URL;
  const key = job ? env.JOB_SIGNING_KEY : env.SIGNING_KEY;
  if (!base?.startsWith("https://") || !key || key.length < 32)
    throw Error("Missing endpoint configuration");
  const path = "/" + task.action,
    stamp = String(Math.floor(Date.now() / 1000)),
    nonce = crypto.randomUUID();
  const body = JSON.stringify(task.data);
  const signature = await sign(
    key,
    path + "." + stamp + "." + nonce + "." + body,
  );
  const response = await fetch(base + path, {
    method: "POST",
    redirect: "error",
    body,
    signal: AbortSignal.timeout(100000),
    headers: {
      "content-type": "application/json",
      "x-time": stamp,
      "x-nonce": nonce,
      "x-signature": signature,
    },
  });
  if (!response.ok) throw Error("Delivery unavailable");
  const result = (await response.json()) as { ok: boolean; action: string };
  if (result?.ok !== true || result.action !== task.action)
    throw Error("Invalid receipt");
}

export default {
  async fetch(req: Request, env: Env) {
    const path = new URL(req.url).pathname;
    if (path === "/webhook") return webhook(req, env);
    if (path === "/hints") return hints(req, env);
    return reply(404);
  },
  async scheduled(event, env) {
    const due = (await env.HINTS.get<Hint[]>("due", "json")) ?? [];
    for (const task of ticks(due, Math.floor(event.scheduledTime / 1000))) {
      if (task.action !== "prepare" || env.JOB_URL) await env.QUEUE.send(task);
    }
  },
  async queue(batch, env) {
    for (const msg of batch.messages) {
      try {
        await forward(msg.body, env);
        msg.ack();
      } catch {
        msg.retry({ delaySeconds: 20 });
      }
    }
  },
} satisfies ExportedHandler<Env, Task>;
