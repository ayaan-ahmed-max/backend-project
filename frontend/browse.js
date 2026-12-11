{
  const byId = (id) => document.getElementById(id);
  const browse = byId("browse");
  const browseTitle = byId("browse-title");
  const shelf = byId("game-shelf");
  const cardTemplate = byId("game-card-template");
  const browseStatus = byId("browse-status");
  const browseRetry = byId("browse-retry");
  const modeNotice = byId("catalogue-mode");
  const liveTestLink = byId("browse-live-test");
  const filters = byId("browse-filters");
  const pagination = byId("browse-pages");
  const previous = byId("browse-previous");
  const next = byId("browse-next");

  const details = byId("game-details");
  const detailTitle = byId("game-title");
  const detailGenre = byId("game-genre");
  const studio = byId("game-studio");
  const description = byId("game-description");
  const caseTitle = byId("case-title");
  const platforms = byId("game-platforms");
  const platformList = byId("platform-list");
  const detailStatus = byId("detail-status");
  const detailRetry = byId("detail-retry");
  const saveForm = byId("save-game");
  const saveSignIn = byId("save-sign-in");
  const saveStatus = byId("save-status");
  const saveSelect = saveForm.elements.namedItem("status");
  const saveButton = saveForm.querySelector("button");
  const savesInProgress = new Set();
  const unconfirmedSaves = new Set();

  const local = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  const testGameId = local ? new URLSearchParams(location.search).get("testGameId") : null;
  let source = location.protocol === "file:" ? "sample" : testGameId === null ? "live" : "test";
  let page = 1;
  let activeFilters = {};
  let optionsRequest = null;
  let request = null;
  let selection = null;

  function refreshAccountControls() {
    const account = session.read();
    for (const link of document.querySelectorAll("[data-member]")) link.hidden = !account;
    for (const link of document.querySelectorAll("[data-guest]")) link.hidden = Boolean(account);
    saveForm.hidden = !account || !selection?.verified;
    saveSignIn.hidden = Boolean(account) || !selection?.verified;
    const id = selection?.game.id;
    const unavailable = savesInProgress.has(id) || unconfirmedSaves.has(id);
    saveButton.disabled = unavailable;
    saveSelect.disabled = unavailable;
  }

  async function fillFilters() {
    const results = await Promise.allSettled([catalogue.listGenres(), catalogue.listPlatforms()]);
    if (source !== "live") return;

    for (const [index, name] of ["genre", "platform"].entries()) {
      const result = results[index];
      if (result.status !== "fulfilled") continue;
      const select = filters.elements.namedItem(name);
      for (const option of result.value) {
        if (Number.isSafeInteger(option?.id) && typeof option.name === "string") {
          select.add(new Option(option.name, option.id));
        }
      }
      select.disabled = false;
    }

    if (results.some((result) => result.status === "rejected")) {
      byId("browse-filter-status").textContent = "Some filter options are unavailable.";
    }
  }

  function renderCard(game, live, signal) {
    const item = cardTemplate.content.firstElementChild.cloneNode(true);
    const button = item.querySelector(".game-card");
    const genre = button.querySelector(".card-genre");
    button.querySelector(".case-title").textContent = game.title;
    genre.textContent = catalogue.genreLabel(game);
    button.title = game.title;

    if (live && !game.genres) {
      genre.textContent = "Loading genre…";
      catalogue.getLiveGame(game.id).then((result) => {
        if (!signal.aborted) genre.textContent = result ? catalogue.genreLabel(result) : "Genre unavailable";
      }).catch(() => {
        if (!signal.aborted) genre.textContent = "Genre unavailable";
      });
    }

    button.addEventListener("click", () => {
      selection = { game, button, live, verified: false };
      detailTitle.textContent = game.title;
      caseTitle.textContent = game.title;
      detailGenre.textContent = genre.textContent;
      saveForm.reset();
      saveStatus.textContent = unconfirmedSaves.has(game.id)
        ? "Check My Collection, then refresh Browse before trying this save again."
        : "";
      browse.hidden = true;
      details.hidden = false;
      detailTitle.focus();
      loadDetails(selection);
    });
    return item;
  }

  function showGames(items, live, signal) {
    shelf.replaceChildren(...items.map((game) => renderCard(game, live, signal)));
    shelf.hidden = !items.length;
    browseStatus.textContent = items.length ? "" : "No games to browse.";
  }

  function showSamples(signal) {
    source = "sample";
    modeNotice.textContent = local
      ? "Sample catalogue. Open a live test game to try saving to My Collection."
      : "Sample catalogue. Collection saves are available on live games.";
    liveTestLink.hidden = !local;
    filters.hidden = true;
    pagination.hidden = true;
    byId("browse-filter-status").textContent = "";
    showGames(catalogue.sampleGames, false, signal);
  }

  async function loadShelf() {
    request?.abort();
    const current = new AbortController();
    request = current;
    shelf.hidden = true;
    pagination.hidden = true;
    browseRetry.hidden = true;
    browseStatus.textContent = "Loading games…";
    modeNotice.textContent = "";
    liveTestLink.hidden = true;

    try {
      if (source === "sample") {
        showSamples(current.signal);
        return;
      }
      if (source === "test") {
        const id = Number(testGameId);
        if (!/^[1-9]\d*$/.test(testGameId) || !Number.isSafeInteger(id)) {
          browseStatus.textContent = "Enter a positive game ID in the test URL.";
          return;
        }

        const game = await catalogue.getLiveGame(id);
        if (current.signal.aborted) return;
        modeNotice.textContent = "Local test catalogue. Game details come from Flask.";
        showGames(game ? [game] : [], true, current.signal);
        if (!game) browseStatus.textContent = "This game is unavailable.";
        return;
      }

      const result = await catalogue.listGames({ ...activeFilters, page, size: 20 }, current.signal);
      if (current.signal.aborted) return;
      filters.hidden = false;
      optionsRequest ??= fillFilters();
      showGames(result.items, true, current.signal);
      page = result.page;
      const lastPage = Math.max(1, Math.ceil(result.total / result.size));
      pagination.hidden = lastPage === 1;
      byId("browse-page").textContent = `Page ${page} of ${lastPage}`;
      previous.disabled = page <= 1;
      next.disabled = page >= lastPage;
    } catch (error) {
      if (current.signal.aborted) return;
      if (source === "live" && [404, 405].includes(error.status)) {
        showSamples(current.signal);
      } else {
        browseStatus.textContent = error.message;
        browseRetry.hidden = false;
      }
    }
  }

  async function loadDetails(current) {
    studio.hidden = true;
    description.hidden = true;
    platforms.hidden = true;
    detailRetry.hidden = true;
    detailStatus.textContent = "Loading game details…";
    current.verified = false;
    refreshAccountControls();

    try {
      const game = current.live ? await catalogue.getLiveGame(current.game.id) : current.game;
      if (selection !== current) return;
      if (!game) {
        detailStatus.textContent = "This game is unavailable.";
        return;
      }

      detailTitle.textContent = game.title;
      caseTitle.textContent = game.title;
      detailGenre.textContent = catalogue.genreLabel(game);
      const developer = game.developer?.trim();
      studio.textContent = developer ? `Developed by ${developer}` : "Studio unavailable";
      description.textContent = game.description?.trim() || "No description available.";
      studio.hidden = false;
      description.hidden = false;
      platformList.replaceChildren(...(game.platforms ?? []).map((platform) => {
        const row = document.createElement("li");
        row.textContent = platform.release_date
          ? `${platform.name} · ${platform.release_date}`
          : platform.name;
        return row;
      }));
      platforms.hidden = !platformList.children.length;
      detailStatus.textContent = "";
      current.verified = current.live;
      refreshAccountControls();
    } catch (error) {
      if (selection !== current) return;
      detailStatus.textContent = error.message;
      detailRetry.hidden = false;
    }
  }

  saveForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const account = session.read();
    const selected = selection;
    if (!selected?.verified || saveButton.disabled) return;
    if (!account) {
      refreshAccountControls();
      saveStatus.textContent = "Sign in to save this game.";
      return;
    }

    const value = saveSelect.value;
    if (!value) return;
    const id = selected.game.id;
    savesInProgress.add(id);
    refreshAccountControls();
    saveStatus.textContent = "Saving to My Collection…";

    try {
      const result = await api.request(`/users/${account.userId}/collection/${id}`, {
        method: "PUT",
        token: account.token,
        body: { status: value }
      });
      if (selection === selected && session.isCurrent(account)) {
        saveStatus.textContent = `Saved as ${result.status} in My Collection.`;
      }
    } catch (error) {
      if (error.status === 401) {
        if (session.isCurrent(account)) session.clear();
        if (!session.read() && selection === selected) location.assign("login.html?required=1");
        return;
      }
      if (session.isCurrent(account)) {
        if (error.status === 0 || error.status >= 500 || error.status === 200 || error.status === 201) {
          unconfirmedSaves.add(id);
        }
        if (selection === selected) {
          saveStatus.textContent = unconfirmedSaves.has(id)
            ? "Could not confirm the save. Check My Collection, then refresh Browse before trying again."
            : error.message;
        }
      }
    } finally {
      savesInProgress.delete(id);
      refreshAccountControls();
    }
  });

  byId("back-to-browse").addEventListener("click", () => {
    const button = selection?.button;
    selection = null;
    details.hidden = true;
    browse.hidden = false;
    (button ?? browseTitle).focus();
  });
  browseRetry.addEventListener("click", () => {
    browseTitle.focus();
    loadShelf();
  });
  detailRetry.addEventListener("click", () => {
    detailTitle.focus();
    if (selection) loadDetails(selection);
  });
  filters.addEventListener("submit", (event) => {
    event.preventDefault();
    activeFilters = Object.fromEntries(
      [...new FormData(filters)].map(([name, value]) => [name, value.trim()]).filter(([, value]) => value)
    );
    page = 1;
    loadShelf();
  });
  previous.addEventListener("click", () => {
    page -= 1;
    loadShelf();
  });
  next.addEventListener("click", () => {
    page += 1;
    loadShelf();
  });
  byId("browse-sign-out").addEventListener("click", () => {
    session.clear();
    unconfirmedSaves.clear();
    refreshAccountControls();
    saveStatus.textContent = "";
    byId("browse-sign-in").focus();
  });
  window.addEventListener("pageshow", refreshAccountControls);

  refreshAccountControls();
  loadShelf();
}
