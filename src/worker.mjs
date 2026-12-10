const BASE_PATH = "/sudoku";

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    // Redirect /sudoku -> /sudoku/ so relative links stay inside /sudoku/
    if (url.pathname === BASE_PATH) {
      return Response.redirect(`${url.origin}${BASE_PATH}/${url.search}`, 301);
    }

    // Serve assets when mounted under /sudoku/...
    if (url.pathname.startsWith(`${BASE_PATH}/`)) {
      const targetUrl = new URL(url.toString());
      targetUrl.pathname = url.pathname.slice(BASE_PATH.length) || "/";
      return env.ASSETS.fetch(new Request(targetUrl.toString(), request));
    }

    // Ignore unrelated paths that happen to match /sudoku* (e.g. /sudoku-other)
    if (url.pathname.startsWith(BASE_PATH)) {
      return fetch(request);
    }

    // Fallback for workers.dev or local dev at /
    return env.ASSETS.fetch(request);
  },
};
