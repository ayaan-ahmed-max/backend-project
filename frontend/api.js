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

    if (response.status === 204) return null;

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

  return { request, requestPage };
})();
