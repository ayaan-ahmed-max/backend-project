# D2 sections led by Lakhan: problem summary, stakeholders, MoSCoW

Each section below is for pasting into the D2 document. This heading and the lines in *italics* are notes for Lee and are not part of the document.

---

## A. Problem summary

Tracking games is a difficult task alongside daily life. Most players have a huge backlog of games they wish to play in their free time, but they're scattered across several storefronts, with dedicated rating and review sites and metadata sites. A gaming community has requested a single database-backed web service for game discovery, recording players' game collections and reading and writing ratings or reviews of games they've played. All players share the one catalogue, but their personal data such as their game records and opinions are owned by them. As such, the service must keep catalogue data and personal data separate, with appropriate access control systems in place so that a player's personal data may only be edited by them, or removed by maintainers in case of publicly visible freeform data (like forum posts or guides). Catalogue maintainers must also be able to correct the catalogue entries without disrupting player records, and invalid requests must be rejected and leave database state unchanged. Beyond core infrastructure, the topic suggests basic community features: profiles, friends and follows, forums and shared guides and media links. The service is an API only and it does not host or run games.

Each requirement is marked explicit if the brief's problem statement or its stakeholder stories state it directly, and implicit if we believe it is required but was not directly mentioned. The topic description's "such a system might include" list (profiles, friends, forums and user content) is treated as implicit: the brief offers these as suggestions based on the stakeholders, not as stated requirements, so including them was our decision.

### Functional requirements

| ID | Requirement | Task | Explicit or implicit | Source |
|---|---|---|---|---|
| FR1 | Browse and search games by title, genre and platform, one page at a time | 2 | Explicit | Problem statement ("discover video games"); Player story (browse by title, genre and platform) |
| FR2 | See a game's details: description, genres, platforms with their release dates, and average rating | 2 (using data from 3 and 5) | Explicit | Problem statement (title, genre, release information and platform availability); Reviewer story (community rating) |
| FR3 | Keep a personal collection of games marked owned, played or wanted, separate from the shared catalogue | 4 | Explicit | Problem statement (owned, played or wanted; separate from the shared catalogue); Collector story |
| FR4 | Changing a game's status updates the existing record and never creates a duplicate | 4 | Explicit | Collector story ("update my record rather than … create repeated entries") |
| FR5 | Rate a game on the agreed scale and write a review; revise your own review but never anyone else's | 5 | Explicit | Problem statement (update their own opinions only); Reviewer story |
| FR6 | Reviews from different players stay separate, even for the same game; the community rating is their average | 5 | Explicit | Player story (reviews "remain distinct"); topic description (community rating) |
| FR7 | Maintainers add games and correct game details and platform links without erasing player collections or reviews | 3 | Explicit | Problem statement (maintainers correct information while preserving player records); Maintainer story |
| FR8 | Invalid ratings, unknown games and changes to another player's data are rejected, leaving existing data unchanged | All | Explicit | Problem statement (invalid ratings, unknown games, inconsistent changes); final stakeholder story |
| FR9 | Register, log in, and keep a profile with a bio and favourite games | 1 | Implicit | Needed so the system knows whose records are whose (problem statement); profiles and favourites from the topic description |
| FR10 | Send and accept friend requests, follow players, and see a feed of their recent activity | 6 | Implicit | Topic description (friend system) |
| FR11 | Discuss games in forum threads and posts | 7 | Implicit | Topic description (forums and discussion boards) |
| FR12 | Share guides, screenshot links and video links for games | 2 | Implicit | Topic description (user-generated content); files replaced by https links (see assumptions) |

### Non-functional requirements

*Notes for Lee: Ayaan's `ayaan_d2_sections.md` section B has the full NFR table with evidence. Use his table in the document; this one only adds the explicit/implicit column. Merge them, or add the column to his.*

| ID | Requirement | Explicit or implicit | Source |
|---|---|---|---|
| NFR1 | Security: passwords stored only as hashes; login needed for every change; maintainer-only routes checked | Implicit | Follows from "without changing those belonging to others": that needs logins, roles and safe passwords |
| NFR2 | Integrity: rules enforced by the database as well as the API | Implicit | Follows from "leave the existing information unchanged": the database must refuse bad data too |
| NFR3 | Consistency: a failed request never leaves a half-finished change | Explicit | Problem statement ("changes that would otherwise leave the system in an inconsistent state") |
| NFR4 | Predictable API: consistent JSON, status codes and error format | Implicit | "Respond appropriately" (problem statement), made concrete by us as one error format |
| NFR5 | Performance: lists are paginated and filtered columns are indexed | Implicit | Our inference: a growing catalogue must stay usable |
| NFR6 | Reproducibility: the system runs from the zip on a clean machine | Implicit | Module brief (the marker runs the submission); not in the problem statement |
| NFR7 | Maintainability: one module per slice, commented code, reviewed changes | Implicit | Our inference: seven people build one system |
| NFR8 | Documentation: README, OpenAPI docs and an organised Bruno collection | Implicit | Module brief (documentation and testing); not in the problem statement |

### Data the system must store

- Users, their role (player or maintainer), profile and favourite games
- Games, their descriptive details, genres, platforms and the release date on each platform
- Each player's collection records and statuses
- Each player's reviews and ratings
- Friendships and follows
- Forum threads and posts; guides, screenshot links and video links
- A history of catalogue changes

### Assumptions

The brief leaves several points open. We decided them as follows, and the design depends on each one.

1. **The service is a web API. Bruno is the client; a browser frontend is an optional extension (E3).** Reason: The brief asks for a web service, and the module assesses the API, database and testing; Bruno is enough to show every endpoint working.
2. **Games are not hosted or run, and no files are uploaded. Guides are text; screenshots and videos are https links.** Reason: The problem statement says the service is "not expected to host or run video games". Storing uploaded files would add storage, size limits and security risk, and a link meets the same need.
3. **Genres and platforms are fixed lists loaded with the seed data. Maintainers can link games to them but can't add new ones.** Reason: Fixed lists keep the catalogue consistent (no near-duplicates such as "RPG" and "Rpg") and keep the browse filters reliable.
4. **Maintainer accounts are created in the seed data. There is no way to become a maintainer through the API.** Reason: Maintainers can change the shared catalogue, so letting anyone grant themselves that role would defeat the point of having it.
5. **Maintainers also moderate: they can remove forum posts, guides and links.** Reason: The maintainer is the only stakeholder responsible for keeping the community usable, so moderation fits that role rather than a new one.
6. **A collection record belongs to a game, not to a platform, and holds one status at a time. So removing a platform from a game never touches player data.** Reason: Platform availability is catalogue data and a player's status is personal data. Keeping them apart means a maintainer correcting platforms can never change a player's records, as the problem statement requires.
7. **Each player has one review per game. Revising it replaces the old version; no review history is kept.** Reason: The Reviewer story asks to "revise my opinion", not to keep a history of it; one review per player per game keeps the community rating fair.
8. **Profiles show a bio and favourite games. Achievements are out of scope because they would need data from the game platforms themselves.** Reason: Achievements would need data from the game platforms themselves, which this service has no access to.
9. **The system runs at small community scale, so SQLite is adequate and performance is judged on seed-data volumes.** Reason: The users are one community, not a large public site, and SQLite needs no database server, which keeps the clean-machine test simple.
10. **Browsing the catalogue and its content needs no login.** Reason: the catalogue holds no personal data, and players expect to look around before signing up.
11. **Lists come back sorted by id, ascending.** Reason: a fixed order means paging is predictable, so page 2 never repeats or skips a game from page 1.

---

## B. Stakeholders

*Notes for Lee: the stakeholder table is already in the document. Add these two tables under it.*

### Competing needs

| Tension | Between | How the design resolves it |
|---|---|---|
| Correcting vs preserving | Maintainers want to fix or remove bad entries; collectors and reviewers want their records kept | Corrections through PATCH; ON DELETE RESTRICT; 409 when deleting a game players have used; change history |
| Openness vs ownership | Players want to see others' collections and reviews; owners want sole control | Anyone can GET; only the owner can PUT, PATCH or DELETE (403 otherwise) |
| Social visibility vs privacy | Social users want activity feeds; some players may not want their activity shared | The feed only shows people you're friends with or follow; a privacy setting is listed as a future improvement |
| Free expression vs quality | Posters want to write freely; the community wants useful forums | Only the author can edit; maintainers can remove posts and content |
| Nuance vs comparability | Reviewers want nuance; players want a score they can compare | A 1 to 10 score plus free text; the community rating is the average and count |

These tensions shaped the database as much as the API. "Correcting vs preserving" is why foreign keys from player data to games use ON DELETE RESTRICT and why deleting a used game returns 409, while links that only describe a game (genres, platforms) use CASCADE. "Openness vs ownership" is why every read is public but every change is checked against the owner.

### How stakeholder needs shape the design

*Notes for Lee: updated from the plan. Fix F9 adds GET /games/{id}/history to the Catalogue Maintainer. Routes match the final rows: following is PUT/DELETE /users/{id}/follow and declining a request is DELETE /friends/requests/{id} (F1, F2, Hussain); DELETE /threads/{id} added (F4, Victor).*

| Stakeholder | Endpoints | Tables |
|---|---|---|
| Every user | /auth/register, /auth/login, /users/{id}, /users/{id}/favourites/{game_id} | users, favourite_games |
| Player | GET /games, GET /games/{id}, GET /genres, GET /platforms | games, genres, game_genres, platforms, game_platforms |
| Collector | /users/{id}/collection | collection_entries |
| Reviewer | /games/{id}/reviews, /reviews/{id}, /games/{id}/rating | reviews |
| Social user | /friends/requests (POST; PATCH to accept, DELETE to decline), /users/{id}/friends, PUT /users/{id}/follow, DELETE /users/{id}/follow, /feed, /games/{id}/threads, /threads/{id}/posts, /games/{id}/content | friendships, follows, threads, posts, user_content |
| Catalogue Maintainer | POST /games, PATCH /games/{id}, /games/{id}/platforms/{platform_id}, DELETE /games/{id}, GET /games/{id}/history, DELETE /threads/{id}, DELETE /posts/{id}, DELETE /content/{id} | games, game_genres, game_platforms, catalogue_changes |
| Development team | Every endpoint (shared error format) | The setup and seed script |

---

## C. MoSCoW priorities

MoSCoW comes from the DSDM Agile Project Framework (Agile Business Consortium, n.d.). It sorts every requirement into one of four groups:
- **Must:** the minimum usable subset. Without it, the system doesn't meet the problem statement or the brief. Never dropped.
- **Should:** important but not vital. The system still works without it.
- **Could:** wanted but less important. The first thing dropped if a deadline is at risk.
- **Won't (this time):** agreed not to be delivered in this project, with a reason.

Priorities are set inside each slice, not between slices, so every member has Must work and keeps their database, web service and testing evidence. Anyone who falls behind drops their own Could items first, then their Should items; a Must at risk gets help from the rest of the group. DSDM recommends keeping Musts to no more than about 60% of the effort, with about 20% in Coulds, so that dropping Coulds absorbs problems.

| Priority | Requirement or feature | Covers | Owner | Why this priority |
|---|---|---|---|---|
| Must | Register and log in, with player and maintainer roles | FR9 | Ayaan | Players can only change their own records if the system knows who they are, and maintainers need a role |
| Must | Shared login and permission checks, and the shared error format | FR8, NFR1, NFR4 | Ayaan | Every "reject the request" story depends on them |
| Must | Browse and search games by title, genre and platform, in pages, with the genre and platform lists | FR1 | Lakhan (platform list: Haarisah) | Explicit in the problem statement and the Player story |
| Must | Game details: genres, platforms with release dates, average rating | FR2 | Lakhan | The problem statement lists title, genre, release information and platform availability |
| Must | Add games; correct details and genres; link and unlink platforms with release dates | FR7 | Haarisah | The Catalogue Maintainer story |
| Must | Block deleting a game that players have data about (409) | FR7, FR8 | Haarisah | The problem statement's "changes that would otherwise leave the system in an inconsistent state" |
| Must | Personal collections: add, change status, remove, list by status, one record per game | FR3, FR4 | Lee | The Collector story |
| Must | Write, revise and list reviews; ratings 1 to 10; one per player per game; average rating | FR5, FR6 | Zeeshan | The Reviewer and Player stories |
| Must | Friend requests: send, accept, decline; list friends | FR10 | Hussain | The project is defined by user-based social features, and this is the core of the friend system |
| Must | Forum threads and posts: create and read | FR11 | Victor | The topic's core social interaction feature |
| Must | Invalid ratings, unknown games and changes to other players' data rejected, with data left unchanged | FR8 | Everyone | Explicit in the problem statement |
| Must | Hashed passwords, database constraints, transactions and consistent errors | NFR1 to NFR4 | Everyone | Without them, the "reject and leave unchanged" story isn't actually true |
| Must | Setup script, seed data, requirements.txt, README, Bruno collection and zip that work on a clean machine | NFR6, NFR8 | Victor | Required by the brief; a submission that won't run can't be marked |
| Must | Bruno happy-path and sad-path tests for every Must endpoint | All FRs | Everyone | The D3 demo and evaluation are judged on this evidence |
| Should | Profile with a bio, viewable by anyone and editable by its owner | FR9 | Ayaan | Part of the topic's customisable profiles; no problem statement story depends on it |
| Should | Change history of catalogue corrections | FR7 | Haarisah | Proves that corrections kept player data, but corrections work without it |
| Should | Deleting your own review | FR5 | Zeeshan | Revising a review already lets players change their opinion |
| Should | Removing a friend; following and unfollowing players | FR10 | Hussain | Completes the friend system; requests alone already make it social |
| Should | Activity feed of friends' and followed players' collections and reviews | FR10 | Hussain | The topic's "see their gaming activities"; the hardest query, so it carries the most risk |
| Should | Editing and deleting posts (authors edit; authors or maintainers delete) | FR11 | Victor | Forums work without editing; moderation matters but comes second |
| Should | Guides, screenshot links and video links | FR12 | Lakhan | The topic's user-generated content; not in the problem statement |
| Should | Indexes on filtered columns | NFR5 | Lakhan and Haarisah | The seed data is small enough without them, but they show database understanding |
| Should | One module per slice, commented code, reviewed pull requests | NFR7 | Everyone | Keeps the code explainable and contributions visible; the system runs without it |
| Should | Automated pytest tests (E1) | NFR3, NFR7 | Everyone (setup: Zeeshan) | Stronger, repeatable evidence; Bruno already covers the Must tests |
| Could | Favourite games on profiles | FR9 | Ayaan | Nice for profiles; no story depends on it |
| Could | OpenAPI (Swagger) documentation (E2) | NFR8 | Lakhan | An enhancement; the README and Bruno collection already document the API |
| Could | Browser client in JavaScript (E3), only after CP4 | None | Unassigned | An extension task in the D3 checklist; Bruno is enough as the client |

**Won't (this time)**

| Feature | Why not |
|---|---|
| Hosting or running games | Explicitly excluded by the problem statement |
| Uploading image or video files | File storage, size limits and security add risk; https links meet the need |
| Achievements | Would need data from the game platforms themselves |
| Notifications (e.g. "your request was accepted") | Needs its own table and delivery method; the friends list and feed show the same information |
| Privacy settings for collections and the feed | Listed as a future improvement (see the competing needs in section 3) |
| Custom lists beyond owned, played and wanted | The problem statement defines these three statuses |
| Review history and "helpful" votes on reviews | Not asked for; revising a review replaces it |
| Adding genres or platforms through the API | Fixed lists in the seed data keep the catalogue consistent |
| Password reset and email verification | Would need an email service |

Reference for D2: Agile Business Consortium (n.d.) *MoSCoW prioritisation*. Available at: https://www.agilebusiness.org/?p=1907 (Accessed: 3 November 2026).

*Notes for Lee: check the Should rows still match the final rows (Hussain: following is PUT; Victor: thread delete). Reference: Agile Business Consortium (n.d.), already in the plan.*
