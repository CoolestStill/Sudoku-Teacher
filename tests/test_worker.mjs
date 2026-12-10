import assert from "node:assert/strict";
import worker from "../src/worker.mjs";

function makeEnv(seenPaths) {
  return {
    ASSETS: {
      fetch: async (req) => {
        const u = new URL(req.url);
        seenPaths.push(u.pathname);
        return new Response(`OK:${u.pathname}`, { status: 200 });
      },
    },
  };
}

// 1. /sudoku without trailing slash -> 301 redirect to /sudoku/
{
  const seen = [];
  const res = await worker.fetch(
    new Request("https://example.com/sudoku?foo=1"),
    makeEnv(seen)
  );
  assert.equal(res.status, 301);
  assert.equal(res.headers.get("location"), "https://example.com/sudoku/?foo=1");
  assert.deepEqual(seen, []);
}

// 2. /sudoku/ -> strips /sudoku and serves /
{
  const seen = [];
  const res = await worker.fetch(
    new Request("https://example.com/sudoku/"),
    makeEnv(seen)
  );
  assert.equal(res.status, 200);
  assert.equal(await res.text(), "OK:/");
  assert.deepEqual(seen, ["/"]);
}

// 3. /sudoku/css/style.css -> strips /sudoku and serves /css/style.css
{
  const seen = [];
  const res = await worker.fetch(
    new Request("https://example.com/sudoku/css/style.css"),
    makeEnv(seen)
  );
  assert.equal(res.status, 200);
  assert.equal(await res.text(), "OK:/css/style.css");
  assert.deepEqual(seen, ["/css/style.css"]);
}

// 4. workers.dev root / -> serves /
{
  const seen = [];
  const res = await worker.fetch(
    new Request("https://sudoku-mastery.workers.dev/"),
    makeEnv(seen)
  );
  assert.equal(res.status, 200);
  assert.deepEqual(seen, ["/"]);
}

console.log("ALL WORKER ROUTING TESTS PASSED");
