const reviews = (() => {
  const byId = id => document.getElementById(id);
  const section = byId("reviews");
  const heading = byId("reviews-title");
  const summary = byId("game-rating");
  const status = byId("reviews-status");
  const retry = byId("reviews-retry");
  const list = byId("review-list");
  const template = byId("review-template");
  const pages = byId("review-pages");
  const previous = byId("review-previous");
  const next = byId("review-next");
  const form = byId("review-form");
  const rating = byId("review-rating");
  const body = byId("review-body");
  const save = byId("review-save");
  const remove = byId("review-delete");
  const feedback = byId("review-feedback");
  const ownerRetry = byId("review-owner-retry");
  const pending = new Set();
  let current = null;

  function renderReview(review, account) {
    const item = template.content.firstElementChild.cloneNode(true);
    item.querySelector(".review-author").textContent = review.user_id === account?.userId
      ? "You" : `Player #${review.user_id}`;
    item.querySelector(".review-score").textContent = `${review.rating}/10`;
    const date = item.querySelector("time");
    date.dateTime = review.created_at;
    date.textContent = new Date(review.created_at).toLocaleDateString("en-GB", {
      day: "numeric", month: "short", year: "numeric"
    });
    const text = item.querySelector("p");
    text.hidden = !review.body;
    text.textContent = review.body ?? "";
    return item;
  }

  function setBusy(busy) {
    for (const control of form.elements) control.disabled = busy;
  }

  function showEditor(review) {
    current.own = review;
    const values = current.draft ?? review;
    rating.value = values?.rating ?? "";
    body.value = values?.body ?? "";
    if (current.draft) {
      feedback.textContent = review?.rating === values.rating && review.body === values.body
        ? "Your review is saved."
        : "Your last change was not confirmed. Your draft is ready to retry.";
    }
    save.textContent = review ? "Update review" : "Post review";
    remove.hidden = !review;
    setBusy(pending.has(current.gameId));
    form.hidden = false;
  }

  function findOwnReview(view) {
    return api.findItem(`/games/${view.gameId}/reviews`,
      review => review.user_id === view.account.userId, view.controller.signal);
  }

  // The author might be on a later page. Keep the public list usable while
  // searching for their review, and leave drafts intact when paging.
  async function loadEditor(view, firstPage) {
    ownerRetry.hidden = true;
    let own = firstPage?.items.find(review => review.user_id === view.account.userId);
    try {
      if (!own && (!firstPage || firstPage.total > firstPage.items.length)) {
        own = await findOwnReview(view);
      }
      if (current === view && session.isCurrent(view.account)) showEditor(own);
    } catch (error) {
      if (current !== view) return;
      feedback.textContent = `Could not check your review. ${error.message}`;
      ownerRetry.hidden = false;
    }
  }

  async function loadPage(view, page) {
    const { gameId, account, controller } = view;
    const { signal } = controller;
    const path = `/games/${gameId}/reviews`;
    view.page = page;
    retry.hidden = true;
    pages.hidden = true;
    status.textContent = "Loading reviews…";

    try {
      const [result, score] = await Promise.all([
        api.requestPage(`${path}?page=${page}&size=5`, { signal }),
        api.request(`/games/${gameId}/rating`, { signal })
      ]);
      if (signal.aborted) return;
      const last = Math.max(1, Math.ceil(result.total / result.size));
      if (page > last) return loadPage(view, last);
      const count = score.review_count;
      summary.textContent = count
        ? `${score.average_rating.toFixed(1)}/10 · ${count} ${count === 1 ? "review" : "reviews"}`
        : "No ratings yet";
      list.replaceChildren(...result.items.map(review => renderReview(review, account)));
      status.textContent = result.total ? "" : "No reviews yet.";
      previous.disabled = page === 1;
      next.disabled = page >= last;
      byId("review-page").textContent = `Page ${page} of ${last}`;

      pages.hidden = last === 1;
      if (account && !view.editorRequested) {
        view.editorRequested = true;
        loadEditor(view, result);
      }
    } catch (error) {
      if (signal.aborted) return;
      status.textContent = `Could not load reviews. ${error.message}`;
      retry.hidden = false;
    }
  }

  function close() {
    current?.controller.abort();
    current = null;
    section.hidden = true;
    form.hidden = true;
    form.reset();
    list.replaceChildren();
  }

  function open(gameId, message = "", draft = null) {
    close();
    const account = session.read();
    current = { gameId, account, draft, controller: new AbortController() };
    section.hidden = false;
    summary.textContent = "";
    ownerRetry.hidden = true;
    byId("review-sign-in").hidden = Boolean(account);
    feedback.textContent = message;
    loadPage(current, 1);
  }

  function goToPage(page) {
    heading.focus();
    loadPage(current, page);
  }

  previous.addEventListener("click", () => goToPage(current.page - 1));
  next.addEventListener("click", () => goToPage(current.page + 1));
  retry.addEventListener("click", () => goToPage(current.page));
  ownerRetry.addEventListener("click", () => {
    feedback.textContent = "";
    loadEditor(current);
  });

  async function write(deleting) {
    if (!current?.account || form.hidden || pending.has(current.gameId)) return;
    const { gameId, account, own } = current;
    if (!session.isCurrent(account)) {
      location.assign("login.html?required=1");
      return;
    }

    const text = body.value.trim();
    if (deleting) {
      if (!own || !window.confirm("Delete your review for this game?")) return;
    } else if ([...text].length > 2000) {
      feedback.textContent = "Shorten your review to 2,000 characters or fewer.";
      body.focus();
      return;
    }

    const method = deleting ? "DELETE" : own ? "PUT" : "POST";
    const path = own ? `/reviews/${own.id}` : `/games/${gameId}/reviews`;
    const data = deleting ? undefined : { rating: Number(rating.value), body: text || null };
    pending.add(gameId);
    setBusy(true);
    feedback.textContent = deleting ? "Deleting review…" : "Saving review…";
    let message;
    let draft = null;
    try {
      // SQLite can reuse an ID after deletion. Check the original game and
      // author again before sending an edit from an older tab.
      if (own) {
        const latest = await findOwnReview(current);
        if (!session.isCurrent(account) || current?.own !== own) return;
        if (latest?.id !== own.id || latest.game_id !== gameId || latest.updated_at !== own.updated_at
          || latest.rating !== own.rating || latest.body !== own.body) {
          open(gameId, "Your review changed elsewhere. Check the latest version before editing.");
          return;
        }
      }
      const saved = await api.request(path, { method, token: account.token, body: data });
      if (!deleting && (saved.user_id !== account.userId || saved.game_id !== gameId
        || saved.rating !== data.rating || saved.body !== data.body)) {
        throw new ApiError(200, "Could not confirm the saved review.");
      }
      message = deleting ? "Review deleted." : own ? "Review updated." : "Review posted.";
    } catch (error) {
      if (error.name === "AbortError") return;
      if (error.status === 401 && session.isCurrent(account)) {
        session.clear();
        location.assign("login.html?required=1");
        return;
      }
      if (api.writeUnconfirmed(error)) {
        message = "Could not confirm the change. Check your review before trying again.";
        draft = data;
      } else if (error.status === 409 || error.status === 404) {
        message = error.message;
      } else {
        if (current?.gameId === gameId && session.isCurrent(account)) {
          feedback.textContent = error.message;
        }
        return;
      }
    } finally {
      pending.delete(gameId);
      if (current?.gameId === gameId) setBusy(false);
    }
    if (current?.gameId === gameId && session.isCurrent(account)) open(gameId, message, draft);
  }

  form.addEventListener("submit", event => {
    event.preventDefault();
    write(false);
  });
  remove.addEventListener("click", () => write(true));

  return { open, close };
})();
