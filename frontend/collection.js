(() => {
  const account = session.read();
  if (!account) {
    location.replace("login.html?required=1");
    return;
  }

  const heading = document.getElementById("collection-title");
  const filter = document.getElementById("collection-filter");
  const shelf = document.getElementById("collection-shelf");
  const status = document.getElementById("collection-status");
  const browse = document.getElementById("collection-browse");
  const feedback = document.getElementById("collection-feedback");
  const retry = document.getElementById("collection-retry");
  const pagination = document.getElementById("collection-pages");
  const previous = document.getElementById("collection-previous");
  const next = document.getElementById("collection-next");
  const pageLabel = document.getElementById("collection-page");
  const template = document.getElementById("collection-card-template");
  const endpoint = `/users/${account.userId}/collection`;
  const pending = new Set();
  let page = 1;
  let request = null;

  function checkSession() {
    if (session.isCurrent(account)) return true;
    location.replace("login.html?required=1");
    return false;
  }

  function setPending(row, busy) {
    for (const control of row.querySelectorAll("select, button")) control.disabled = busy;
  }

  function renderEntry(entry, signal) {
    const row = template.content.firstElementChild.cloneNode(true);
    row.dataset.gameId = entry.game_id;
    const title = row.querySelector(".case-title");
    const genre = row.querySelector(".card-genre");
    let gameTitle = `Game #${entry.game_id}`;
    title.textContent = gameTitle;
    genre.textContent = "Loading game details…";

    const form = row.querySelector("form");
    const select = form.elements.namedItem("status");
    const remove = row.querySelector("[data-remove]");
    select.value = entry.status;
    select.setAttribute("aria-label", `Status for ${gameTitle}`);
    remove.setAttribute("aria-label", `Remove ${gameTitle}`);
    setPending(row, pending.has(entry.game_id));

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      changeEntry(entry, "PUT", gameTitle, select.value);
    });
    remove.addEventListener("click", () => changeEntry(entry, "DELETE", gameTitle));

    catalogue.getLiveGame(entry.game_id).then((game) => {
      if (signal.aborted) return;
      if (!game) {
        genre.textContent = "Game details unavailable";
        return;
      }
      gameTitle = game.title;
      title.textContent = gameTitle;
      genre.textContent = catalogue.genreLabel(game);
      select.setAttribute("aria-label", `Status for ${gameTitle}`);
      remove.setAttribute("aria-label", `Remove ${gameTitle}`);
    }).catch(() => {
      if (!signal.aborted) genre.textContent = "Game details could not be loaded";
    });

    return row;
  }

  async function loadCollection() {
    if (!checkSession()) return;
    request?.abort();
    const current = new AbortController();
    request = current;
    status.textContent = "Loading your collection…";
    browse.hidden = true;
    shelf.hidden = true;
    pagination.hidden = true;
    retry.hidden = true;

    const query = new URLSearchParams({ page, size: 20 });
    if (filter.value) query.set("status", filter.value);

    try {
      const result = await api.requestPage(`${endpoint}?${query}`, { signal: current.signal });
      if (current.signal.aborted || !checkSession()) return;
      const lastPage = Math.max(1, Math.ceil(result.total / result.size));
      if (result.page > lastPage) {
        page = lastPage;
        return loadCollection();
      }

      page = result.page;
      shelf.replaceChildren(...result.items.map((entry) => renderEntry(entry, current.signal)));
      shelf.hidden = !result.items.length;
      status.textContent = result.items.length ? "" : filter.value
        ? "No games match this status."
        : "Your collection is empty.";
      browse.hidden = Boolean(filter.value || result.items.length);
      pagination.hidden = lastPage === 1;
      pageLabel.textContent = `Page ${page} of ${lastPage}`;
      previous.disabled = page <= 1;
      next.disabled = page >= lastPage;
    } catch (error) {
      if (current.signal.aborted) return;
      status.textContent = error.message;
      retry.hidden = false;
    }
  }

  async function changeEntry(entry, method, title, value) {
    const id = entry.game_id;
    if (pending.has(id) || !checkSession()) return;
    pending.add(id);
    const row = () => shelf.querySelector(`[data-game-id="${id}"]`);
    const restoreFocus = row()?.contains(document.activeElement);
    setPending(row(), true);
    feedback.textContent = method === "DELETE" ? `Removing ${title}…` : `Saving ${title}…`;

    try {
      const result = method === "PUT"
        ? await api.saveCollectionEntry(account, id, value)
        : await api.request(`${endpoint}/${id}`, { method, token: account.token });
      if (!checkSession()) return;
      feedback.textContent = method === "DELETE"
        ? `Removed ${title}.`
        : `Saved ${title} as ${result.status}.`;
      await loadCollection();
    } catch (error) {
      if (error.status === 401 && session.isCurrent(account)) {
        session.clear();
        checkSession();
        return;
      }
      if (!checkSession()) return;
      feedback.textContent = error.message;
      if (error.status === 404 || api.writeUnconfirmed(error)) {
        await loadCollection();
      } else {
        const currentRow = row();
        if (currentRow) currentRow.querySelector("select").value = entry.status;
      }
    } finally {
      pending.delete(id);
      const currentRow = row();
      if (currentRow) setPending(currentRow, false);
      if (restoreFocus && document.activeElement === document.body) {
        (currentRow?.querySelector("select") ?? heading).focus();
      }
    }
  }

  filter.addEventListener("change", () => {
    page = 1;
    feedback.textContent = "";
    loadCollection();
  });
  previous.addEventListener("click", () => {
    page -= 1;
    heading.focus();
    loadCollection();
  });
  next.addEventListener("click", () => {
    page += 1;
    heading.focus();
    loadCollection();
  });
  retry.addEventListener("click", () => {
    heading.focus();
    loadCollection();
  });
  document.getElementById("collection-sign-out").addEventListener("click", () => {
    session.clear();
    location.replace("login.html");
  });
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) loadCollection();
  });

  loadCollection();
})();
