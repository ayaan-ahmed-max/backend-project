class ApiError extends Error {
  constructor(status, message, field = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.field = field;
  }
}

const api = (() => {
  // An empty base uses the same Flask address that served the page.
  const baseUrl = "";

  async function request(path, { method = "GET", body, token, signal } = {}) {
    const headers = new Headers({ Accept: "application/json" });
    if (body !== undefined) headers.set("Content-Type", "application/json");
    if (token) headers.set("Authorization", `Bearer ${token}`);

    let response;
    try {
      response = await fetch(baseUrl + path, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
        signal
      });
    } catch (error) {
      if (error.name === "AbortError") throw error;
      throw new ApiError(0, "Could not reach the game API. Try again.");
    }

    if (response.status === 204 && method === "DELETE") return null;

    let result;
    try {
      result = await response.json();
    } catch (error) {
      if (error.name === "AbortError") throw error;
      const message = response.ok
        ? "The game API returned an unexpected response."
        : `The request failed (HTTP ${response.status}).`;
      throw new ApiError(response.status, message);
    }

    if (!response.ok) {
      const error = result?.error;
      throw new ApiError(
        response.status,
        error?.message || `The request failed (HTTP ${response.status}).`,
        error?.field
      );
    }

    if (method === "DELETE" || !result || typeof result !== "object" || Array.isArray(result)) {
      throw new ApiError(response.status, "The game API returned an unexpected response.");
    }
    return result;
  }

  async function requestPage(path, options) {
    const result = await request(path, options);
    if (!Array.isArray(result?.items)
      || !Number.isSafeInteger(result.page) || result.page < 1
      || !Number.isSafeInteger(result.size) || result.size < 1
      || !Number.isSafeInteger(result.total) || result.total < 0) {
      throw new ApiError(200, "The game API returned an invalid page.");
    }
    return result;
  }

  // Neither the collection nor the reviews API has a single-entry GET.
  async function findItem(path, matches, signal) {
    for (let page = 1; ; page += 1) {
      const result = await requestPage(`${path}?page=${page}&size=100`, { signal });
      if (result.page !== page) throw new ApiError(200, "The game API returned an invalid page.");
      const item = result.items.find(matches);
      if (item || !result.items.length || page * result.size >= result.total) return item;
    }
  }

  async function saveCollectionEntry(account, gameId, status) {
    const entry = await request(`/users/${account.userId}/collection/${gameId}`, {
      method: "PUT",
      token: account.token,
      body: { status }
    });
    if (entry.user_id !== account.userId || entry.game_id !== gameId || entry.status !== status) {
      throw new ApiError(200, "Could not confirm the saved collection status.");
    }
    return entry;
  }

  function writeUnconfirmed(error) {
    return error.status === 0 || error.status >= 500 || (error.status >= 200 && error.status < 300);
  }

  return { request, requestPage, findItem, saveCollectionEntry, writeUnconfirmed };
})();
