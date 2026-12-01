import catalog from "../docs/catalog.json";

const categories = new Set(["general", ...catalog.cases.map(item => item.id)]);
const styles = new Set(catalog.styles.map(style => style.id));

function json(value, status = 200) {
  return Response.json(value, {status, headers: {"Cache-Control": "no-store"}});
}

function validRating(value) {
  return value && Object.keys(value).sort().join(",") === "category,helpful,shown" &&
    categories.has(value.category) && Array.isArray(value.shown) && value.shown.length === 3 &&
    value.shown.every(style => styles.has(style)) && new Set(value.shown).size === 3 &&
    (value.helpful === null || value.shown.includes(value.helpful));
}

async function readRating(request) {
  const reader = request.body?.getReader();
  if (!reader) return null;
  let size = 0;
  let text = "";
  const decoder = new TextDecoder();
  try {
    while (true) {
      const {done, value} = await reader.read();
      if (done) return JSON.parse(text + decoder.decode());
      size += value.byteLength;
      if (size > 1024) {
        await reader.cancel();
        return null;
      }
      text += decoder.decode(value, {stream: true});
    }
  } catch {
    return null;
  } finally {
    reader.releaseLock();
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const feedback = env.FEEDBACK_ENABLED === "true" && Boolean(env.FEEDBACK_DB && env.FEEDBACK_LIMIT) &&
      typeof env.PRIVACY_CONTACT === "string" && /^(mailto:[^\s@]+@[^\s@]+|https:\/\/[^\s]+)$/.test(env.PRIVACY_CONTACT);
    if (url.pathname === "/api/status" && request.method === "GET") {
      return json({ready: false, feedback, privacyContact: feedback ? env.PRIVACY_CONTACT : null});
    }
    if (url.pathname === "/api/feedback-summary" && request.method === "GET" && feedback) {
      const {results} = await env.FEEDBACK_DB.prepare(
        "SELECT category, style, shown, helpful FROM feedback_counts WHERE shown >= 20"
      ).all();
      const scores = {};
      for (const row of results) {
        (scores[row.category] ??= {})[row.style] = (row.helpful + 2) / (row.shown + 4);
      }
      return json(scores);
    }
    if (url.pathname === "/api/feedback" && request.method === "POST" && feedback) {
      if (request.headers.get("Origin") !== url.origin) return json({saved: false}, 403);
      if (request.headers.get("Content-Type")?.split(";")[0].trim() !== "application/json") {
        return json({saved: false}, 415);
      }
      const value = await readRating(request);
      if (!validRating(value)) return json({saved: false}, 400);
      const key = request.headers.get("CF-Connecting-IP") ?? "unavailable";
      if (!(await env.FEEDBACK_LIMIT.limit({key})).success) return json({saved: false}, 429);
      const upsert = env.FEEDBACK_DB.prepare(`
        INSERT INTO feedback_counts (category, style, shown, helpful) VALUES (?, ?, 1, ?)
        ON CONFLICT(category, style) DO UPDATE
        SET shown = shown + 1, helpful = helpful + excluded.helpful
      `);
      await env.FEEDBACK_DB.batch(value.shown.map(style =>
        upsert.bind(value.category, style, Number(style === value.helpful))
      ));
      return json({saved: true});
    }
    if (url.pathname.startsWith("/api/")) return json({error: "Not found"}, 404);
    return env.ASSETS.fetch(request);
  },
};
