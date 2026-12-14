// Run with node --test frontend/tests/client.test.mjs. No server or packages required.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";

// Load the same plain scripts as the browser, with a fresh cache per test.
const source = ["api.js", "catalogue.js"]
  .map(file => readFileSync(new URL(`../${file}`, import.meta.url), "utf8"))
  .join("\n");
function client(fetch) {
  return runInNewContext(`${source}\n({ api, catalogue })`, { fetch, Headers, URLSearchParams });
}

test("combined filters use the catalogue's title, genre and platform parameters", async () => {
  let url;
  const { catalogue } = client(async path => {
    url = new URL(path, "http://localhost");
    return Response.json({ page: 1, size: 20, total: 1, items: [{ id: 3, title: "Hades" }] });
  });
  const page = await catalogue.listGames({ title: "H&d", genre: 2, platform: 4, page: 1, size: 20 });
  assert.equal(page.items[0].id, 3);
  assert.equal(url.pathname, "/games");
  assert.deepEqual(Object.fromEntries(url.searchParams), {
    title: "H&d", genre: "2", platform: "4", page: "1", size: "20"
  });
});

test("a mismatched game is never cached as a verified case", async () => {
  let attempts = 0;
  const { catalogue } = client(async () => Response.json({
    id: ++attempts === 1 ? 4 : 3, title: "Hades", genres: [], platforms: []
  }));
  await assert.rejects(catalogue.getLiveGame(3), /invalid game details/);
  const first = catalogue.getLiveGame(3);
  assert.equal(first, catalogue.getLiveGame(3));
  assert.equal((await first).id, 3);
  assert.equal(attempts, 2);
});

test("an existing review can belong to a player on a later page", async () => {
  const seen = [];
  const { api } = client(async path => {
    seen.push(path);
    const page = seen.length;
    const items = Array.from({ length: 100 }, (_, i) => ({ user_id: 100 * (page - 1) + i + 1 }));
    return Response.json({ page, size: 100, total: 300, items });
  });
  const review = await api.findItem("/games/3/reviews", item => item.user_id === 101);
  assert.equal(review.user_id, 101);
  assert.deepEqual(seen, ["/games/3/reviews?page=1&size=100", "/games/3/reviews?page=2&size=100"]);
});

test("a repeated page stops the lookup instead of looping or reporting a missing entry", async () => {
  const { api } = client(async () => Response.json({
    page: 1, size: 1, total: 2, items: [{ game_id: 3 }]
  }));
  await assert.rejects(api.findItem("/users/2/collection", item => item.game_id === 5), /invalid page/);
});

test("a collection write requires the server to confirm the player, game and status", async () => {
  const account = { userId: 2, token: "test-token" };
  const entry = { user_id: 2, game_id: 3, status: "wanted" };
  for (const change of [{ user_id: 5 }, { game_id: 4 }, { status: "played" }]) {
    const { api } = client(async () => Response.json({ ...entry, ...change }));
    await assert.rejects(api.saveCollectionEntry(account, 3, "wanted"), api.writeUnconfirmed);
  }
  const { api } = client(async (path, options) => {
    assert.equal(path, "/users/2/collection/3");
    assert.equal(options.method, "PUT");
    assert.equal(options.headers.get("Authorization"), "Bearer test-token");
    assert.deepEqual(JSON.parse(options.body), { status: "wanted" });
    return Response.json(entry, { status: 201 });
  });
  assert.deepEqual(await api.saveCollectionEntry(account, 3, "wanted"), entry);
});

test("only a successful delete accepts an empty response", async () => {
  const { api } = client(async () => new Response(null, { status: 204 }));
  assert.equal(await api.request("/reviews/1", { method: "DELETE" }), null);
  await assert.rejects(api.request("/games/3/reviews", { method: "POST" }), api.writeUnconfirmed);
});

test("a dropped response needs reconciliation, an ownership rejection keeps its message", async () => {
  const offline = client(async () => { throw new TypeError("connection lost"); });
  const denied = client(async () => Response.json({ error: { message: "owner only" } }, { status: 403 }));
  const options = { method: "DELETE" };
  await assert.rejects(offline.api.request("/reviews/1", options), offline.api.writeUnconfirmed);
  await assert.rejects(denied.api.request("/reviews/1", options), error =>
    error.status === 403 && error.message === "owner only" && !denied.api.writeUnconfirmed(error));
});
