
# D2 Evaluation Plan and Traceability Matrix

**Name:** Hussain Mansour  
**Student ID:** 25184802  
**Module:** CMP5387  
**D2 responsibility:** Evaluation ideas and requirements traceability matrix

## Evaluation Approach

For the evaluation, we need to check whether the system meets the requirements agreed in D2.

Each functional requirement is linked to its API endpoints and planned Bruno tests. We will compare the actual responses with the expected results and check the database where necessary.

We also need to test invalid requests, missing records and permission errors. A request returning the correct error code is not enough if it has already changed the database.

The Bruno test names below are proposed names for the team's shared collection. They will need to match the final requests saved in Bruno.

This document describes planned tests and expected results. Actual results will be recorded during D3 after the backend has been implemented.

## 1. Functional Requirements Traceability Matrix

| ID | Requirement | Endpoint(s) | Bruno test name(s) | Planned test | Expected result | Evidence |
|---|---|---|---|---|---|---|
| FR1 | Browse and filter games | `GET /games` | `FR1_BrowseGames_200`<br>`FR1_CombinedFilters_200`<br>`FR1_InvalidPage_400` | Search by title, genre and platform. Combine filters and test invalid pagination. | 200 with matching games and correct pagination. Invalid page format gives 400. | Bruno responses and database |
| FR2 | View game details | `GET /games/{id}`<br>`GET /games/{id}/rating` | `FR2_GameDetails_200`<br>`FR2_UnknownGame_404` | Request a game available on multiple platforms and compare its rating with the rating endpoint. | Correct description, genres, platforms, release dates and average rating. Unknown game gives 404. | Bruno and seed data |
| FR3 | Manage personal collections | `GET /users/{id}/collection`<br>`PUT /users/{id}/collection/{game_id}`<br>`DELETE /users/{id}/collection/{game_id}` | `FR3_AddCollection_201`<br>`FR3_ListCollection_200`<br>`FR3_DeleteCollection_204` | Add a game as wanted, view the collection and remove the entry. | 201 when created, 200 when listed and 204 when deleted. | Bruno and database |
| FR4 | Update collection status without duplicates | `PUT /users/{id}/collection/{game_id}` | `FR4_UpdateStatus_200`<br>`FR4_RepeatPUT_200` | Add a game as wanted, change it to played and repeat the request. | 201, 200 and 200. Only one collection record exists. | Bruno and database row count |
| FR5 | Review games and prevent unauthorised changes | `POST /games/{id}/reviews`<br>`PUT /reviews/{id}`<br>`DELETE /reviews/{id}` | `FR5_CreateReview_201`<br>`FR5_InvalidRating_422`<br>`FR5_EditOtherReview_403`<br>`FR5_DeleteReview_204` | Create and edit a review, submit rating 11 and try editing another player's review. Test deleting an owned review if implemented. | Valid requests succeed. Invalid rating gives 422 and editing another player's review gives 403. | Bruno and before/after GET |
| FR6 | Separate reviews and calculate average ratings | `GET /games/{id}/reviews`<br>`GET /games/{id}/rating` | `FR6_ListReviews_200`<br>`FR6_AverageRating_200` | Two players review the same game with different ratings. | Both reviews remain separate and the average and count are correct. | Bruno and database |
| FR7 | Maintain catalogue data without losing player records | `POST /games`<br>`PATCH /games/{id}`<br>`PUT /games/{id}/platforms/{platform_id}`<br>`DELETE /games/{id}` | `FR7_CreateGame_201`<br>`FR7_EditGame_200`<br>`FR7_UpdatePlatform_200`<br>`FR7_ProtectedDelete_409` | Correct a description and release date, then try deleting a game with reviews. | Corrections succeed without changing player data. Protected deletion gives 409. | Bruno and database |
| FR8 | Reject invalid or unauthorised changes | Relevant write endpoints across all tasks | `FR8_UnknownResource_404`<br>`FR8_UnauthorisedEdit_403`<br>`FR8_InvalidValue_422` | Request an unknown resource, change another player's data and submit invalid values. | Correct error codes and existing data unchanged. | Bruno and before/after GET |
| FR9 | Register, log in and manage profiles | `POST /auth/register`<br>`POST /auth/login`<br>`GET /users/{id}`<br>`PATCH /users/{id}` | `FR9_Register_201`<br>`FR9_Login_200`<br>`FR9_EditProfile_200`<br>`FR9_EditOtherProfile_403` | Register, log in, edit own profile and attempt to edit another user's profile. | Registration 201, login 200, owner edit allowed and another user's edit rejected with 403. | Bruno |
| FR10 | Friends, following and activity feed | `POST /friends/requests`<br>`PATCH /friends/requests/{id}`<br>`DELETE /friends/requests/{id}`<br>`GET /users/{id}/friends`<br>`DELETE /friends/{user_id}`<br>`PUT /users/{id}/follow`<br>`DELETE /users/{id}/follow`<br>`GET /feed` | `FR10_SendRequest_201`<br>`FR10_AcceptRequest_200`<br>`FR10_DeclineRequest_204`<br>`FR10_ListFriends_200`<br>`FR10_RemoveFriend_204`<br>`FR10_FollowUser_201`<br>`FR10_UnfollowUser_204`<br>`FR10_GetFeed_200` | Send and accept a request, check accepted friends, follow and unfollow users, then check their recent activity. Also test declining and removing a friend. | Correct relationships stored, permissions enforced and feed contains relevant activity without duplicates. | Bruno and database |
| FR11 | Forum discussions | `GET /games/{id}/threads`<br>`POST /games/{id}/threads`<br>`DELETE /threads/{id}`<br>`GET /threads/{id}/posts`<br>`POST /threads/{id}/posts`<br>`PATCH /posts/{id}`<br>`DELETE /posts/{id}` | `FR11_CreateThread_201`<br>`FR11_CreatePost_201`<br>`FR11_EditOtherPost_403`<br>`FR11_DeleteThread_204`<br>`FR11_DeletePost_204` | Create a thread and post. Try editing another player's post. Test authorised thread and post deletion if the Should features are implemented. | Valid creation gives 201. Unauthorised editing gives 403. Authorised deletion gives 204. | Bruno and database |
| FR12 | Guides and media links | `GET /games/{id}/content`<br>`POST /games/{id}/content`<br>`DELETE /content/{id}` | `FR12_CreateGuide_201`<br>`FR12_InvalidLink_422`<br>`FR12_DeleteContent_204` | Add a guide, submit a non-HTTPS media link and delete owned content. | Valid guide gives 201, invalid link gives 422 and authorised deletion gives 204. | Bruno |

The FR10 endpoints above include the proposed PUT follow and DELETE decline design from my Task 6 documentation. They must be confirmed with the group before being treated as the final API specification.

The delete endpoints for FR11 and FR12 are included to match Victor's forum design and the group's user-content requirements. They will only be marked as passed if implemented and tested.

## 2. Non-Functional Requirements Traceability Matrix

| ID | Requirement | Bruno test name(s) | Planned test | Expected result | Evidence |
|---|---|---|---|---|---|
| NFR1 | Security | `NFR1_NoToken_401`<br>`NFR1_MaintainerOnly_403` | Access a protected route without a token, try accessing a maintainer route as a player and inspect stored passwords. | 401 without authentication, 403 without permission and passwords stored only as hashes. | Bruno and database |
| NFR2 | Database integrity | `NFR2_InvalidData_422` plus direct database tests | Attempt invalid ratings, duplicate relationships and invalid foreign keys. | API rejects invalid data and database constraints prevent invalid records even when the API is bypassed. | Bruno, SQLite errors and pytest |
| NFR3 | Consistent transactions | `NFR3_RejectedWrite_403` plus transaction pytest test | Force a failure during a multi-step update and compare database records before and after. | No partial changes are saved. | pytest and database |
| NFR4 | Consistent API errors | `NFR4_ErrorFormat_400`<br>`NFR4_ErrorFormat_422` | Send invalid requests to endpoints from different team members. | Errors use the same JSON structure with `code`, `message` and `field`. | Bruno responses |
| NFR5 | Performance | `NFR5_LargeSeed_FilteredGames_200` | Generate a separate test database containing thousands of games, then measure filtered GET requests. | Responses meet the group's agreed performance target under the defined local test conditions. | Bruno timings and performance report |
| NFR6 | Reproducibility | `NFR6_CleanInstall_Browse_200` plus setup checks | Install the project on a clean machine using the README, create the database and start the API. | The system runs and the documented requests work. | Clean-machine test record |
| NFR7 | Maintainability | Not applicable – repository inspection | Check project structure, comments, branches and pull requests. | Features are organised into modules and changes are reviewed. | GitHub repository |
| NFR8 | Documentation | `NFR8_DocumentedRequests_200` | Follow the README and run the Bruno collection. Check OpenAPI documentation if implemented. | The instructions work and the documented endpoints match the application. | README, Bruno and documentation review |

### NFR5 – Performance Test

The original plan used 20 seeded games, but that is too small to provide meaningful evidence about filtering performance.

For this test, we will generate a larger dataset in a separate test database, ideally at least 5,000 games, with enough genre and platform links to make the filters useful.

We will then:

1. Run `GET /games` using different combinations of title, genre and platform filters.
2. Test pagination on the larger dataset.
3. Repeat the requests to collect a range of timings.
4. Compare the measured results with the team's local target of 200 ms.
5. Record the dataset size, test conditions and results.

The 200 ms figure is our group's proposed local performance target, not a guarantee that every request will always complete within that time.

The test results should include typical response time and slower requests, rather than just the fastest result. We should also check whether the database indexes are being used.

The generated performance dataset is separate from Victor's normal seed data used for the project demo.

No performance results have been measured yet.

## 3. Task 6 – Detailed Evaluation

My Task 6 work covers FR10: friend requests, friendships, follows and the activity feed.

The main aim is to check that users can connect with each other while preventing duplicate relationships, self-friendships and unauthorised changes.

### Test 1 – Send Friend Request

**Bruno test:** `FR10_SendRequest_201`

**Steps:**
1. Log in as user 7.
2. Send a friend request to user 2.
3. Check the friendships table.

**Expected result:**

The API returns 201 and creates one pending relationship.

The `requested_by` field contains user 7. The smaller user ID is stored in `user_low_id`.

### Test 2 – Prevent Duplicate Friend Requests

**Bruno test:** `FR10_DuplicateRequest_409`

**Steps:**
1. Send a request from user 7 to user 2.
2. Repeat the request.
3. Try sending the request in the opposite direction.

**Expected result:**

The repeated requests return 409. Only one friendship row exists for the pair.

This checks the UNIQUE constraint on `(user_low_id, user_high_id)`.

### Test 3 – Accept Friend Request

**Bruno test:** `FR10_AcceptRequest_200`

**Steps:**
1. User 7 sends a request to user 2.
2. Log in as user 2.
3. Accept the pending request.
4. Check both users' friends lists.

**Expected result:**

The API returns 200 and changes the relationship from pending to accepted.

Both users appear in each other's accepted friends lists, and there is still only one friendship record.

### Test 4 – Check Request Permissions

**Bruno test:** `FR10_WrongRecipient_403`

**Steps:**
1. User 7 sends a request to user 2.
2. Log in as a different existing user who is not the recipient.
3. Try accepting the request.
4. Check the friendship record again.

**Expected result:**

The API returns 403 because only the recipient can accept it.

The request remains pending and no other records change.

### Test 5 – Prevent Self-Friendship

**Bruno test:** `FR10_SelfFriend_422`

**Steps:**
1. Log in as user 7.
2. Try sending a friend request to user 7.

**Expected result:**

The API returns 422, and no friendship record is created.

The database CHECK constraint should also prevent a record where the lower and higher user IDs are the same.

### Test 6 – Decline Friend Request

**Bruno test:** `FR10_DeclineRequest_204`

**Steps:**
1. User 7 sends a request to user 2.
2. Log in as user 2.
3. Decline the request.
4. Check the friendships table.

**Expected result:**

The API returns 204 and deletes the pending request.

This uses the proposed DELETE endpoint, which needs final approval from the group.

### Test 7 – List and Remove Friends

**Bruno tests:** `FR10_ListFriends_200`, `FR10_RemoveFriend_204`

**Steps:**
1. Create an accepted friendship between users 7 and 2.
2. Request user 7's friends list.
3. Remove the friendship as user 7.
4. Request the friends list again.

**Expected result:**

The accepted friend appears in the first list.

Removing the friendship returns 204, and the friend no longer appears in the second list.

Neither user's collections or reviews are deleted.

### Test 8 – Follow and Unfollow

**Bruno tests:** `FR10_FollowUser_201`, `FR10_RepeatFollow_200`, `FR10_UnfollowUser_204`

**Steps:**
1. Log in as user 7.
2. Follow user 2 using PUT.
3. Repeat the same PUT request.
4. Check the follows table.
5. Unfollow user 2.

**Expected result:**

The first PUT returns 201 and the repeated PUT returns 200.

Only one follow record is stored.

Unfollowing returns 204 and removes the relationship.

The follow request does not require a request body.

### Test 9 – Prevent Self-Following

**Bruno test:** `FR10_SelfFollow_422`

**Steps:**
1. Log in as user 7.
2. Try following user 7.

**Expected result:**

The API returns 422.

The database CHECK constraint should also prevent a row with the same follower and followee IDs.

### Test 10 – Activity Feed

**Bruno test:** `FR10_GetFeed_200`

**Steps:**
1. Create an accepted friendship between users 7 and 2.
2. User 2 adds a game to their collection or writes a review.
3. Log in as user 7.
4. Request the activity feed.

**Expected result:**

User 2's activity appears in user 7's feed.

The feed is sorted from newest to oldest and returns the correct pagination details.

### Test 11 – Prevent Duplicate Feed Activities

**Bruno test:** `FR10_FeedNoDuplicates_200`

**Steps:**
1. Create an accepted friendship between users 7 and 2.
2. User 7 also follows user 2.
3. User 2 writes a review.
4. Request user 7's activity feed.

**Expected result:**

The activity appears once, even though user 2 is both a friend and followed.

### Test 12 – Rejected Requests Leave Data Unchanged

**Bruno tests:** `FR10_WrongRecipient_403`, `FR10_DuplicateRequest_409`

For every rejected write, I will check the relevant records before and after sending the request.

For example, if the wrong user tries to accept a friend request, the API should return 403 and the request should remain pending.

This checks that unsuccessful operations do not leave unwanted changes in the database.

## 4. Recording Actual Results

For D3, the evaluation matrix will be extended with two columns:

- **Actual result:** What happened when the test was run.
- **Verdict:** Met, Partly Met or Not Met.

We will compare expected and actual results and record any failures.

If a test fails, we should explain what happened, whether the problem was fixed and whether the requirement was fully met.

The Must requirements will be checked first.

Should and Could features will also be evaluated when implemented. If a feature is not completed, it will be recorded as a limitation rather than marked as passed.

## 5. Dependencies and Limitations

Task 6 depends on Ayaan's users table and shared authentication.

The activity feed also depends on Lee's `collection_entries` table and Zeeshan's `reviews` table.

The feed uses the current collection and review records rather than a separate activity history table.

This means it cannot show every past status change or activity that has been deleted.

The example user IDs, response fields and Bruno test names will be confirmed against Victor's final seed data and the shared Bruno collection.

The proposed API methods must also be agreed with the group before implementation.

At this stage, the document is an evaluation plan. No completed Bruno, pytest or performance test results are being claimed.
