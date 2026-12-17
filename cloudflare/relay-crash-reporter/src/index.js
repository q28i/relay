/**
 * Relay Crash Reporter — Cloudflare Worker
 *
 * Receives sanitized crash reports from Relay Desktop, validates & rate-limits
 * requests, redacts any accidental secrets/PII, deduplicates bursts, and
 * forwards compact embeds to a private DISCORD_WEBHOOK_URL secret.
 */

const MAX_BODY_BYTES = 16 * 1024; // 16 KB
const RATE_WINDOW_MS = 60 * 1000; // 1 minute
const MAX_REQ_PER_IP = 10;
const DEDUPE_WINDOW_MS = 5 * 60 * 1000; // 5 minutes

const ipHits = new Map();
const recentSignatures = new Map();

function sanitizeText(str, maxLen = 1000) {
  if (!str || typeof str !== "string") return "";
  let s = str
    .replace(/https:\/\/discord(app)?\.com\/api\/webhooks\/[^\s"']+/gi, "[REDACTED_WEBHOOK]")
    .replace(/\b[A-Za-z0-9_-]{24}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}\b/g, "[REDACTED_TOKEN]")
    .replace(/\bgh[pousr]_[A-Za-z0-9_]{20,}\b/g, "[REDACTED_GH_TOKEN]")
    .replace(/\+?\d[\d\s\-()]{7,15}\d/g, "[REDACTED_PHONE]");
  return s.slice(0, maxLen);
}

function isRateLimited(ip) {
  const now = Date.now();
  const entry = ipHits.get(ip) || { count: 0, resetAt: now + RATE_WINDOW_MS };
  if (now > entry.resetAt) {
    entry.count = 1;
    entry.resetAt = now + RATE_WINDOW_MS;
  } else {
    entry.count += 1;
  }
  ipHits.set(ip, entry);
  return entry.count > MAX_REQ_PER_IP;
}

export default {
  async fetch(request, env) {
    if (request.method !== "POST") {
      return new Response(JSON.stringify({ error: "Method not allowed" }), {
        status: 405,
        headers: { "Content-Type": "application/json" },
      });
    }

    const url = new URL(request.url);
    if (url.protocol !== "https:" && url.hostname !== "localhost" && url.hostname !== "127.0.0.1") {
      return new Response(JSON.stringify({ error: "HTTPS required" }), {
        status: 400,
        headers: { "Content-Type": "application/json" },
      });
    }

    const ip = request.headers.get("CF-Connecting-IP") || "unknown";
    if (isRateLimited(ip)) {
      return new Response(JSON.stringify({ error: "Rate limit exceeded" }), {
        status: 429,
        headers: { "Content-Type": "application/json" },
      });
    }

    const contentLength = Number(request.headers.get("content-length") || "0");
    if (contentLength > MAX_BODY_BYTES) {
      return new Response(JSON.stringify({ error: "Payload too large" }), {
        status: 413,
        headers: { "Content-Type": "application/json" },
      });
    }

    let rawText;
    try {
      rawText = await request.text();
    } catch {
      return new Response(JSON.stringify({ error: "Invalid request body" }), {
        status: 400,
        headers: { "Content-Type": "application/json" },
      });
    }

    if (rawText.length > MAX_BODY_BYTES) {
      return new Response(JSON.stringify({ error: "Payload too large" }), {
        status: 413,
        headers: { "Content-Type": "application/json" },
      });
    }

    let payload;
    try {
      payload = JSON.parse(rawText);
    } catch {
      return new Response(JSON.stringify({ error: "Malformed JSON" }), {
        status: 400,
        headers: { "Content-Type": "application/json" },
      });
    }

    if (!payload || typeof payload !== "object" || !payload.report_id || !payload.version || !payload.error_type) {
      return new Response(JSON.stringify({ error: "Missing required fields (report_id, version, error_type)" }), {
        status: 400,
        headers: { "Content-Type": "application/json" },
      });
    }

    const dedupeKey = `${payload.device_id || "unknown"}:${payload.error_type}:${payload.startup_phase || ""}`;
    const now = Date.now();
    const lastSeen = recentSignatures.get(dedupeKey);
    if (lastSeen && now - lastSeen < DEDUPE_WINDOW_MS) {
      return new Response(JSON.stringify({ status: "deduplicated", report_id: payload.report_id }), {
        status: 202,
        headers: { "Content-Type": "application/json" },
      });
    }
    recentSignatures.set(dedupeKey, now);

    if (!env.DISCORD_WEBHOOK_URL) {
      return new Response(JSON.stringify({ error: "Reporter webhook not configured" }), {
        status: 503,
        headers: { "Content-Type": "application/json" },
      });
    }

    const isTest = Boolean(payload.is_test);
    const embed = {
      title: isTest ? "Relay — Synthetic Test Report" : "Relay — Startup / Runtime Failure",
      color: isTest ? 0x0d9488 : 0xef4444,
      fields: [
        { name: "Device", value: sanitizeText(String(payload.device_id || "unknown"), 64), inline: true },
        { name: "Version", value: sanitizeText(String(payload.version), 32), inline: true },
        { name: "Platform", value: sanitizeText(`${payload.os_version || "Windows"} ${payload.arch || ""}`, 64), inline: true },
        { name: "Component", value: sanitizeText(String(payload.startup_phase || "Launcher"), 64), inline: true },
        { name: "Error", value: sanitizeText(String(payload.error_type), 128), inline: true },
        { name: "Report ID", value: sanitizeText(String(payload.report_id), 64), inline: true },
      ],
      description: payload.traceback
        ? "```text\n" + sanitizeText(String(payload.traceback), 1500) + "\n```"
        : "No traceback provided.",
      timestamp: payload.timestamp || new Date().toISOString(),
    };

    const discordResp = await fetch(env.DISCORD_WEBHOOK_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ embeds: [embed] }),
    });

    if (discordResp.status === 429) {
      return new Response(JSON.stringify({ error: "Upstream rate limited" }), {
        status: 429,
        headers: { "Content-Type": "application/json" },
      });
    }

    if (!discordResp.ok) {
      return new Response(JSON.stringify({ error: "Upstream delivery failed" }), {
        status: 502,
        headers: { "Content-Type": "application/json" },
      });
    }

    return new Response(JSON.stringify({ status: "delivered", report_id: payload.report_id }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  },
};
