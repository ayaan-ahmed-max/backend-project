# Task 1 D2 rows: users, auth and profiles

**Owner:** Ayaan Ahmed

**Conventions used in the examples**
- Requests marked "Token" send the header `Authorization: Bearer <token>`, using the token returned by login.
- User 7 (`pixelknight`) is the player registered in the happy path. User 2 (`mira_plays`, `mira@example.com`) is an existing seeded player. Game 3 is an existing seeded game. Ids 99999 do not exist. The names and titles are placeholders until Victor's seed data is agreed.
- Sad inputs and sad outputs are numbered so that each input lines up with its output. Each one becomes a Bruno request with the same name.
- Sad paths follow the plan's order of checks: 401, then 400, then 422, then 404, then 403, then 409.

---

## Build status (22 Dec)

The rows below are the D2 design and are kept as submitted, so D3 can compare design with implementation. Every difference is recorded in the design change log (section 11 of `CMP5387_Group_Plan.md`).

| Route | Method | Priority | Status | Tests |
|---|---|---|---|---|
| /auth/register | POST | Must | Built as designed, plus: username trimmed, email lowercased, wrong value types give 400 `<field> must be a string` | Bruno `users` 01 to 09; pytest `app/users/tests/test_users_routes.py` |
| /auth/login | POST | Must | Built as designed, plus: email lowercased, wrong value types give 400 | Bruno `users` 10 to 13; pytest |
| /users/{id} | GET | Should | Built 22 Dec (reopened after CP4), without favourites | Bruno `users` 14 to 16; pytest `app/users/tests/test_profile_routes.py` |
| /users/{id} | PATCH | Should | Built 22 Dec (reopened after CP4), without favourites | Bruno `users` 17 to 26; pytest `app/users/tests/test_profile_routes.py` |
| /users/{id}/favourites/{game_id} | PUT | Could | Dropped; the favourite_games table was not created | None |
| /users/{id}/favourites/{game_id} | DELETE | Could | Dropped | None |

**Shared code (built):** `ApiError` and the shared error handlers in `app/errors.py` (Flask's own 405, 415 and 500 also use the shared format, with 415 turned into 400); `login_required`, `maintainer_required` and `check_owner` in `app/auth.py`. `login_required` gives three 401 messages: `authentication required`, `token has expired` and `invalid token`.

**Seed data:** the placeholder users in the examples now match `seed.py`: user 7 is `pixelknight` (`pixel@example.com`) and user 2 is `mira_plays` (`mira@example.com`).

---

## 1. Endpoint inventory rows

| FR | Priority | Route | Method | Description | Users | Happy input | Happy output (status and body) | Sad inputs | Sad outputs (status and body) |
|---|---|---|---|---|---|---|---|---|---|
| FR9 | Must | /auth/register | POST | Creates a new player account. The password is stored only as a hash and the role is always `player`. | Anyone | `{"username": "pixelknight", "email": "pixel@example.com", "password": "correct-horse-42"}` | **201**<br>`{"id": 7, "username": "pixelknight", "role": "player", "bio": null, "created_at": "2026-11-17T10:30:00Z"}` | 1. No password: `{"username": "pixelknight", "email": "pixel@example.com"}`<br>2. Role field in the body: `{"username": "pixelknight", "email": "pixel@example.com", "password": "correct-horse-42", "role": "maintainer"}`<br>3. Password shorter than 8 characters: `{"username": "pixelknight", "email": "pixel@example.com", "password": "abc123"}`<br>4. Invalid email format: `{"username": "pixelknight", "email": "pixel-at-example", "password": "correct-horse-42"}`<br>5. Duplicate email: `{"username": "pixelknight", "email": "mira@example.com", "password": "correct-horse-42"}`<br>6. Duplicate username: `{"username": "mira_plays", "email": "pixel@example.com", "password": "correct-horse-42"}` | 1. **400** `{"error": {"code": 400, "message": "password is required", "field": "password"}}`<br>2. **400** `{"error": {"code": 400, "message": "unknown field: role", "field": "role"}}`<br>3. **422** `{"error": {"code": 422, "message": "password must be at least 8 characters", "field": "password"}}`<br>4. **422** `{"error": {"code": 422, "message": "email is not a valid email address", "field": "email"}}`<br>5. **409** `{"error": {"code": 409, "message": "email is already registered", "field": "email"}}`<br>6. **409** `{"error": {"code": 409, "message": "username is already taken", "field": "username"}}` |
| FR9 | Must | /auth/login | POST | Checks the email and password and returns a token that the client sends with every later request. | Anyone | `{"email": "pixel@example.com", "password": "correct-horse-42"}` | **200**<br>`{"access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...", "token_type": "Bearer", "expires_in": 3600, "user_id": 7}` | 1. No password: `{"email": "pixel@example.com"}`<br>2. Wrong password: `{"email": "pixel@example.com", "password": "wrong-password-1"}`<br>3. Email with no account: `{"email": "nobody@example.com", "password": "correct-horse-42"}` | 1. **400** `{"error": {"code": 400, "message": "password is required", "field": "password"}}`<br>2. **401** `{"error": {"code": 401, "message": "incorrect email or password", "field": null}}`<br>3. **401** `{"error": {"code": 401, "message": "incorrect email or password", "field": null}}` |
| FR9 | Should | /users/{id} | GET | Returns a user's public profile and favourite games. Never returns the email or password hash. | Anyone | `GET /users/7`<br>No body, no token | **200**<br>`{"id": 7, "username": "pixelknight", "role": "player", "bio": "RPG fan and trophy hunter", "created_at": "2026-11-17T10:30:00Z", "favourites": [{"game_id": 3, "title": "Hades"}]}` | 1. Id that is not a number: `GET /users/abc`<br>2. User that doesn't exist: `GET /users/99999` | 1. **400** `{"error": {"code": 400, "message": "id must be an integer", "field": "id"}}`<br>2. **404** `{"error": {"code": 404, "message": "user not found", "field": "id"}}` |
| FR9 | Should | /users/{id} | PATCH | Changes the bio, the username, or both, on the caller's own profile. Only `bio` and `username` are accepted: a body with neither, or with any other field except `role`, gives 400. The role can't be changed (403). | Owner only | `PATCH /users/7`<br>Token: user 7<br>`{"bio": "Mostly RPGs and roguelikes", "username": "pixelknight_91"}` | **200**<br>`{"id": 7, "username": "pixelknight_91", "role": "player", "bio": "Mostly RPGs and roguelikes", "created_at": "2026-11-17T10:30:00Z", "favourites": [{"game_id": 3, "title": "Hades"}]}` | 1. No token: `PATCH /users/7` with `{"bio": "Mostly RPGs and roguelikes"}`<br>2. Field that is not accepted (token: user 7): `PATCH /users/7` with `{"email": "new@example.com"}`<br>3. Username longer than 30 characters (token: user 7): `{"username": "pixelknight_the_trophy_hunter_1991"}`<br>4. User that doesn't exist (token: user 7): `PATCH /users/99999` with `{"bio": "Hello"}`<br>5. Another player's profile (token: user 7): `PATCH /users/2` with `{"bio": "Edited by someone else"}`<br>6. Changing your own role (token: user 7): `PATCH /users/7` with `{"role": "maintainer"}`<br>7. Username already taken (token: user 7): `PATCH /users/7` with `{"username": "mira_plays"}` | 1. **401** `{"error": {"code": 401, "message": "authentication required", "field": null}}`<br>2. **400** `{"error": {"code": 400, "message": "unknown field: email", "field": "email"}}`<br>3. **422** `{"error": {"code": 422, "message": "username must be 30 characters or fewer", "field": "username"}}`<br>4. **404** `{"error": {"code": 404, "message": "user not found", "field": "id"}}`<br>5. **403** `{"error": {"code": 403, "message": "you can only edit your own profile", "field": null}}`<br>6. **403** `{"error": {"code": 403, "message": "role cannot be changed through the API", "field": "role"}}`<br>7. **409** `{"error": {"code": 409, "message": "username is already taken", "field": "username"}}` |
| FR9 | Could | /users/{id}/favourites/{game_id} | PUT | Adds a game to the caller's favourites. Idempotent: repeating the request leaves one record. | Owner only | `PUT /users/7/favourites/3`<br>Token: user 7<br>No body | **201** when added<br>`{"user_id": 7, "game_id": 3}`<br>**200** if already a favourite<br>`{"user_id": 7, "game_id": 3}` | 1. No token: `PUT /users/7/favourites/3`<br>2. Unknown game (token: user 7): `PUT /users/7/favourites/99999`<br>3. Another player's favourites (token: user 7): `PUT /users/2/favourites/3` | 1. **401** `{"error": {"code": 401, "message": "authentication required", "field": null}}`<br>2. **404** `{"error": {"code": 404, "message": "game not found", "field": "game_id"}}`<br>3. **403** `{"error": {"code": 403, "message": "you can only change your own favourites", "field": null}}` |
| FR9 | Could | /users/{id}/favourites/{game_id} | DELETE | Removes a game from the caller's favourites. | Owner only | `DELETE /users/7/favourites/3`<br>Token: user 7<br>No body | **204**<br>No body | 1. No token: `DELETE /users/7/favourites/3`<br>2. Game that is not in the favourites (token: user 7): `DELETE /users/7/favourites/5`<br>3. Another player's favourites (token: user 7): `DELETE /users/2/favourites/3` | 1. **401** `{"error": {"code": 401, "message": "authentication required", "field": null}}`<br>2. **404** `{"error": {"code": 404, "message": "favourite not found", "field": "game_id"}}`<br>3. **403** `{"error": {"code": 403, "message": "you can only change your own favourites", "field": null}}` |

---

## 2. Database design rows

| FR | Table | Columns (type) | Keys and relationships | Constraints |
|---|---|---|---|---|
| FR9 (also FR8, NFR1) | users | id (INTEGER)<br>username (VARCHAR(30))<br>email (VARCHAR(254))<br>password_hash (VARCHAR(255))<br>role (VARCHAR(10))<br>bio (VARCHAR(500))<br>created_at (DATETIME) | PK: id<br>No foreign keys of its own.<br>One to many: referenced by user_id (or equivalent) in favourite_games, collection_entries, reviews, friendships, follows, threads, posts, user_content and catalogue_changes.<br>Many to many with games through favourite_games. | username UNIQUE NOT NULL<br>email UNIQUE NOT NULL<br>password_hash NOT NULL (hash only, never the readable password)<br>role CHECK (role IN ('player', 'maintainer')) NOT NULL DEFAULT 'player'<br>created_at NOT NULL DEFAULT CURRENT_TIMESTAMP<br>bio optional (NULL allowed)<br>CHECK (length(username) BETWEEN 1 AND 30)<br>CHECK (length(email) <= 254)<br>CHECK (bio IS NULL OR length(bio) <= 500) |
| FR9 | favourite_games | user_id (INTEGER)<br>game_id (INTEGER) | PK: (user_id, game_id), composite<br>FK: user_id references users.id<br>FK: game_id references games.id ON DELETE RESTRICT<br>Link table for the many to many relationship between users and games. | The composite PK stops the same game being favourited twice by one user.<br>Both columns NOT NULL (as part of the PK).<br>ON DELETE RESTRICT on game_id: a game that is someone's favourite can't be deleted (the API returns 409). |

Note on the users table: SQLite treats VARCHAR(n) as a label only and does not enforce the length, so the length CHECKs above make the database enforce the limits as well as the API's 422.

---

## 3. Design decisions

| Decision | Alternative rejected | Reason | Trade-off |
|---|---|---|---|
| Login uses a token (JWT) that the client sends with every request | Server-side sessions, where the server keeps a record of who is logged in | Bruno, our client, can attach the token to every request, so testing is simple, and the server stores nothing about logins | A token can't be cancelled before it expires, so tokens expire after 1 hour |
| The ownership check is a function called inside each route | A decorator that runs before the route | The owner of a review or post is only known once the record has been found, and the agreed order of checks puts 404 (not found) before 403 (not yours). A decorator would run too early and break that order | Each route must remember to call the check; a missing call would be caught by the 403 Bruno tests |
| An unknown email at login gives 401 with the same message as a wrong password | 404 "user not found" | A different response would reveal which emails are registered, which helps an attacker | A user who mistypes their email gets a less specific message |
| Any field an endpoint doesn't accept gives 400, but a role field on PATCH /users/{id} gives 403 | Silently ignoring unknown fields, or 422 for all of them | Ignoring fields hides client bugs. An unexpected field is a badly formed request (400), while a logged-in user trying to change their own role is a permission problem (403). One rule for every slice means the same mistake gets the same answer everywhere | Clients must send only the fields each endpoint accepts |

---

## 4. Assumptions

1. **Tokens expire after 1 hour.** A request with an expired token gets 401 and the user logs in again. A short lifetime limits the damage if a token is stolen.
2. **Logout happens on the client, with no logout endpoint.** The client discards the token. A JWT is not stored on the server, so there is nothing for a logout endpoint to delete.
3. **Users log in with their email and password.** The email is unique and is collected at registration, while the username can be changed through the profile.
4. **An unknown email at login gives 401, with the same message as a wrong password.** This stops the API revealing which emails are registered.
