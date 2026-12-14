// Browse fixtures are kept separate from real catalogue responses.
const catalogue = (() => {
  const games = [
    {
      id: 1,
      title: "Quiet Orbit",
      genres: [{ id: 1, name: "Sci-fi" }],
      developer: "Signal House",
      description: "Explore an abandoned station at the edge of a quiet solar system. Follow the last transmission through dark corridors and empty observation decks."
    },
    {
      id: 2,
      title: "Mossbound",
      genres: [{ id: 2, name: "Exploration" }],
      developer: "Fernlight Studio",
      description: "Follow the old paths through a forest reclaiming its ruins. Search for the landmarks left by the people who once lived there."
    },
    {
      id: 3,
      title: "Ember Circuit",
      genres: [{ id: 3, name: "Racing" }],
      developer: "Apex Lantern",
      description: "Race through floodlit street circuits after the rain. Learn the late braking points and tight corners of a city built for night racing."
    }
  ];

  const detailRequests = new Map();
  const queue = [];
  let active = 0;

  function startQueuedRequests() {
    while (active < 4 && queue.length) fetchGame(queue.shift());
  }

  async function fetchGame({ id, resolve, reject }) {
    active += 1;
    try {
      const game = await api.request(`/games/${id}`);
      if (game.id !== id || typeof game.title !== "string" || !game.title.trim()
        || !Array.isArray(game.genres) || !Array.isArray(game.platforms)) {
        throw new ApiError(200, "The game API returned invalid game details.");
      }
      resolve(game);
    } catch (error) {
      detailRequests.delete(id);
      if (error.status === 404) resolve(null);
      else reject(error);
    } finally {
      active -= 1;
      startQueuedRequests();
    }
  }

  function getLiveGame(id) {
    if (!detailRequests.has(id)) {
      const request = new Promise((resolve, reject) => queue.push({ id, resolve, reject }));
      detailRequests.set(id, request);
      startQueuedRequests();
    }
    return detailRequests.get(id);
  }

  function genreLabel(game) {
    const names = (game.genres ?? []).map(({ name }) => name.trim()).filter(Boolean);
    return names.join(", ") || "Genre unavailable";
  }

  async function listGames(params, signal) {
    const query = new URLSearchParams(params);
    const result = await api.requestPage(`/games?${query}`, { signal });
    if (result.page !== params.page || result.items.some(game =>
      !Number.isSafeInteger(game?.id) || typeof game.title !== "string" || !game.title.trim())) {
      throw new ApiError(200, "The game API returned an invalid catalogue.");
    }
    return result;
  }

  async function listOptions(path) {
    const options = [];
    let page = 1;
    while (true) {
      const result = await api.requestPage(`${path}?page=${page}&size=100`);
      if (result.page !== page) throw new ApiError(200, "The game API returned an invalid page.");
      options.push(...result.items);
      if (!result.items.length || result.page * result.size >= result.total) return options;
      page = result.page + 1;
    }
  }

  return {
    getLiveGame,
    genreLabel,
    listGames,
    listGenres: () => listOptions("/genres"),
    listPlatforms: () => listOptions("/platforms"),
    sampleGames: games
  };
})();
