{
  const byId = (id) => document.getElementById(id);
  const browse = byId("browse");
  const browseTitle = byId("browse-title");
  const shelf = byId("game-shelf");
  const cardTemplate = byId("game-card-template");
  const browseStatus = byId("browse-status");
  const browseRetry = byId("browse-retry");
  const modeNotice = byId("catalogue-mode");
  const filterRetry = byId("filter-retry");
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
  const saveRetry = byId("save-retry");
  const savesInProgress = new Set();

  const local = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  const testGameId = local ? new URLSearchParams(location.search).get("testGameId") : null;
  const source = location.protocol === "file:" ? "sample" : testGameId === null ? "live" : "test";
  let page = 1;
  let activeFilters = {};
  let request = null;
  let selection = null;

  function refreshAccountControls() {
    const account = session.read();
    for (const link of document.querySelectorAll("[data-member]")) link.hidden = !account;
    for (const link of document.querySelectorAll("[data-guest]")) link.hidden = Boolean(account);
    saveForm.hidden = !account || !selection?.verified;
    saveSignIn.hidden = Boolean(account) || !selection?.verified;
    const busy = !selection?.statusReady || savesInProgress.has(selection.game.id);
    saveButton.disabled = busy;
    saveSelect.disabled = busy;
    saveRetry.hidden = saveForm.hidden || !selection?.checkFailed;
  }

  async function fillFilters() {
    filterRetry.hidden = true;
    const message = byId("browse-filter-status");
    message.textContent = "";
    const options = { genre: catalogue.listGenres, platform: catalogue.listPlatforms };
    const results = await Promise.allSettled(Object.entries(options).map(async ([name, list]) => {
      const select = filters.elements.namedItem(name);
      if (!select.disabled) return;
      for (const option of await list()) {
        if (Number.isSafeInteger(option?.id) && typeof option.name === "string") {
          select.add(new Option(option.name, option.id));
        }
      }
      select.disabled = false;
    }));

    if (results.some((result) => result.status === "rejected")) {
      message.textContent = "Some filter options are unavailable. You can still search by title.";
      filterRetry.hidden = false;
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
      selection = { game, button, live, verified: false, controller: new AbortController() };
      detailTitle.textContent = game.title;
      caseTitle.textContent = game.title;
      detailGenre.textContent = genre.textContent;
      saveForm.reset();
      saveStatus.textContent = "";
      browse.hidden = true;
      details.hidden = false;
      window.scrollTo(0, 0);
      detailTitle.focus({ preventScroll: true });
      loadDetails(selection);
    });
    return item;
  }

  function showGames(items, live, signal) {
    shelf.replaceChildren(...items.map((game) => renderCard(game, live, signal)));
    shelf.hidden = !items.length;
    browseStatus.textContent = items.length ? "" : Object.keys(activeFilters).length
      ? "No games match these filters."
      : "No games to browse.";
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

    try {
      if (source === "sample") {
        modeNotice.textContent = "Sample catalogue. Start the Flask server to browse and save real games.";
        showGames(catalogue.sampleGames, false, current.signal);
        return;
      }
      if (source === "test") {
        byId("full-catalogue").hidden = false;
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
      const lastPage = Math.max(1, Math.ceil(result.total / result.size));
      if (result.page > lastPage) {
        page = lastPage;
        return loadShelf();
      }
      showGames(result.items, true, current.signal);
      page = result.page;
      pagination.hidden = lastPage === 1;
      byId("browse-page").textContent = `Page ${page} of ${lastPage}`;
      previous.disabled = page <= 1;
      next.disabled = page >= lastPage;
    } catch (error) {
      if (current.signal.aborted) return;
      browseStatus.textContent = [404, 405].includes(error.status)
        ? "The catalogue API is unavailable. Check that the latest Flask server is running."
        : error.message;
      browseRetry.hidden = false;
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
        detailGenre.textContent = "";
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
      if (current.live) {
        checkSavedStatus();
        reviews.open(game.id);
      }
    } catch (error) {
      if (selection !== current) return;
      detailGenre.textContent = "";
      detailStatus.textContent = error.message;
      detailRetry.hidden = false;
    }
  }

  async function checkSavedStatus() {
    const current = selection;
    const account = session.read();
    if (!current?.verified || !account) return;
    const id = current.game.id;
    current.statusReady = false;
    current.checkFailed = false;
    refreshAccountControls();
    if (savesInProgress.has(id)) {
      saveStatus.textContent = "Saving to My Collection…";
      return;
    }

    saveStatus.textContent = "Checking My Collection…";
    try {
      const entry = await api.findItem(`/users/${account.userId}/collection`,
        item => item.game_id === id, current.controller.signal);
      if (selection !== current || !session.isCurrent(account)) return;
      current.savedStatus = entry?.status ?? "";
      saveSelect.value = current.savedStatus;
      current.statusReady = true;
      saveStatus.textContent = entry ? `In My Collection as ${entry.status}.` : "Not in My Collection.";
    } catch (error) {
      if (selection !== current || !session.isCurrent(account)) return;
      current.checkFailed = true;
      saveStatus.textContent = `Could not check My Collection. ${error.message}`;
    } finally {
      refreshAccountControls();
    }
  }

  saveRetry.addEventListener("click", checkSavedStatus);
  saveForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const account = session.read();
    if (!selection?.verified || saveButton.disabled) return;
    if (!account) {
      refreshAccountControls();
      saveStatus.textContent = "Sign in to save this game.";
      return;
    }

    const value = saveSelect.value;
    if (!value) return;
    const id = selection.game.id;
    const stillOpen = () => selection?.verified && selection.game.id === id && session.isCurrent(account);
    savesInProgress.add(id);
    refreshAccountControls();
    saveStatus.textContent = "Saving to My Collection…";

    try {
      const result = await api.saveCollectionEntry(account, id, value);
      if (stillOpen()) {
        selection.statusReady = true;
        selection.savedStatus = result.status;
        saveSelect.value = result.status;
        saveStatus.textContent = `Saved as ${result.status} in My Collection.`;
      }
    } catch (error) {
      if (error.status === 401) {
        if (session.isCurrent(account)) {
          session.clear();
          location.assign("login.html?required=1");
        }
        return;
      }
      if (stillOpen()) {
        if (api.writeUnconfirmed(error) || !selection.statusReady) {
          savesInProgress.delete(id);
          await checkSavedStatus();
          return;
        }
        saveSelect.value = selection.savedStatus;
        saveStatus.textContent = error.message;
      }
    } finally {
      savesInProgress.delete(id);
      refreshAccountControls();
    }
  });

  byId("back-to-browse").addEventListener("click", () => {
    const button = selection?.button;
    selection?.controller.abort();
    reviews.close();
    selection = null;
    details.hidden = true;
    browse.hidden = false;
    (button ?? browseTitle).focus();
  });
  filterRetry.addEventListener("click", fillFilters);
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
  filters.addEventListener("reset", () => {
    activeFilters = {};
    page = 1;
    loadShelf();
  });
  previous.addEventListener("click", () => {
    page -= 1;
    browseTitle.focus();
    loadShelf();
  });
  next.addEventListener("click", () => {
    page += 1;
    browseTitle.focus();
    loadShelf();
  });
  byId("browse-sign-out").addEventListener("click", () => {
    session.clear();
    refreshAccountControls();
    saveStatus.textContent = "";
    if (selection?.verified) reviews.open(selection.game.id);
    byId("browse-sign-in").focus();
  });
  window.addEventListener("pageshow", (event) => {
    refreshAccountControls();
    if (event.persisted && selection?.verified) {
      saveStatus.textContent = "";
      checkSavedStatus();
      reviews.open(selection.game.id);
    }
  });

  refreshAccountControls();
  if (source === "live") {
    filters.hidden = false;
    fillFilters();
  }
  loadShelf();
}
