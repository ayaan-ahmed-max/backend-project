const session = (() => {
  const key = "gameShelf.session";

  function clear() {
    try {
      sessionStorage.removeItem(key);
    } catch {
      // Some browser settings disable storage for this page.
    }
  }

  function read() {
    try {
      const saved = sessionStorage.getItem(key);
      if (!saved) return null;
      const account = JSON.parse(saved);
      if (account?.token && typeof account.token === "string"
        && Number.isSafeInteger(account.userId) && account.userId > 0
        && Number.isFinite(account.expiresAt) && account.expiresAt > Date.now()) {
        return account;
      }
    } catch {
      // Treat unreadable session data as signed out.
    }
    clear();
    return null;
  }

  function start({ access_token: token, user_id: userId, expires_in: lifetime }) {
    if (!token || typeof token !== "string" || !Number.isSafeInteger(userId) || userId < 1
      || !Number.isFinite(lifetime) || lifetime <= 0) {
      throw new Error("The API did not return a valid sign-in session.");
    }

    try {
      const expiresAt = Date.now() + lifetime * 1000;
      sessionStorage.setItem(key, JSON.stringify({ token, userId, expiresAt }));
    } catch {
      throw new Error("Sign-in needs browser session storage. Enable it and try again.");
    }
  }

  function isCurrent(account) {
    const current = read();
    return current?.token === account.token && current.userId === account.userId;
  }

  return { read, start, clear, isCurrent };
})();
