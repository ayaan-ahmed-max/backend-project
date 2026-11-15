
# Task 6 D2 rows: friends, follows and activity feed

**Name:** Hussain Mansour  
**Student ID:** 25184802  
**Task:** Friends, Following and Activity Feed  
**Requirements:** FR10 and relevant FR8 validation  
**Status:** Proposed D2 design, not yet implemented or tested.

## Conventions

- The example users are user 7 (`pixelknight`) and user 2 (`mira_plays`), matching the proposed seed data in Ayaan's and Victor's documents. The exact IDs will be checked once the seed database is available.
- User 6 is used as an example of another existing player with no relationship to the requester. This will need confirming against the seed data.
- `Token: user 7` means an authentication token belonging to user 7.
- Request ID 14, review ID 12 and the timestamps are example values, not actual API responses.
- The API follows the shared error contract: 400 for malformed requests, 401 for missing authentication, 403 for permission errors, 404 for unknown resources, 409 for conflicts and 422 for invalid values.
- Lists use the format `{"items":[],"page":1,"size":20,"total":0}`. The default page size is 20 and the maximum is 100.
- The proposed Task 6 design uses PUT for following and a separate DELETE endpoint for declining friend requests. These changes still need final team agreement.

## 1. Endpoint Inventory

These rows are intended for Zeeshan's combined endpoint inventory.

| FR | Priority | Route | Method | Description | Users | Happy input | Happy output (status and body) | Sad inputs | Sad outputs (status and body) |
|---|---|---|---|---|---|---|---|---|---|
| FR10, FR8 | Must | `/friends/requests` | POST | Sends a pending friend request to another player. Each pair of users is stored once. | Logged-in player | Token: user 7.<br>`POST /friends/requests`<br>`{"user_id":2}` | **201**<br>`{"id":14,"user_low_id":2,"user_high_id":7,"requested_by":7,"status":"pending","created_at":"2026-11-17T10:00:00Z"}` | 1. No token.<br>2. Missing user_id: `{}`.<br>3. Unexpected field: `{"user_id":2,"note":"hi"}`.<br>4. User 7 requests themselves: `{"user_id":7}`.<br>5. Unknown user: `{"user_id":99999}`.<br>6. Request or friendship already exists between users 2 and 7. | 1. **401** `{"error":{"code":401,"message":"authentication required","field":null}}`<br>2. **400** `{"error":{"code":400,"message":"user_id is required","field":"user_id"}}`<br>3. **400** `{"error":{"code":400,"message":"unknown field: note","field":"note"}}`<br>4. **422** `{"error":{"code":422,"message":"cannot send a friend request to yourself","field":"user_id"}}`<br>5. **404** `{"error":{"code":404,"message":"user not found","field":"user_id"}}`<br>6. **409** `{"error":{"code":409,"message":"friendship or request already exists","field":"user_id"}}` |
| FR10, FR8 | Must | `/friends/requests/{id}` | PATCH | Accepts a pending request. Only the recipient can accept it. The existing record changes to accepted. | Request recipient only | Token: user 2.<br>`PATCH /friends/requests/14`<br>`{"action":"accept"}` | **200**<br>`{"id":14,"user_low_id":2,"user_high_id":7,"requested_by":7,"status":"accepted","created_at":"2026-11-17T10:00:00Z"}` | 1. No token.<br>2. Missing action: `{}`.<br>3. Unexpected field: `{"action":"accept","status":"accepted"}`.<br>4. Invalid action: `{"action":"decline"}`.<br>5. Unknown request ID: 99999.<br>6. Sender user 7 tries to accept.<br>7. Request is already accepted. | 1. **401** `{"error":{"code":401,"message":"authentication required","field":null}}`<br>2. **400** `{"error":{"code":400,"message":"action is required","field":"action"}}`<br>3. **400** `{"error":{"code":400,"message":"unknown field: status","field":"status"}}`<br>4. **422** `{"error":{"code":422,"message":"action must be accept; use DELETE to decline","field":"action"}}`<br>5. **404** `{"error":{"code":404,"message":"friend request not found","field":"id"}}`<br>6. **403** `{"error":{"code":403,"message":"only the recipient may accept this request","field":null}}`<br>7. **409** `{"error":{"code":409,"message":"friend request is not pending","field":"id"}}` |
| FR10, FR8 | Must | `/friends/requests/{id}` | DELETE | Declines a pending request by removing it. Accepted friendships cannot be declined. | Request recipient only | Token: user 2.<br>`DELETE /friends/requests/14`<br>No body. | **204** No Content | 1. No token.<br>2. Unknown request ID: 99999.<br>3. Sender user 7 attempts to decline.<br>4. Recipient attempts to decline an accepted request. | 1. **401** `{"error":{"code":401,"message":"authentication required","field":null}}`<br>2. **404** `{"error":{"code":404,"message":"friend request not found","field":"id"}}`<br>3. **403** `{"error":{"code":403,"message":"only the recipient may decline this request","field":null}}`<br>4. **409** `{"error":{"code":409,"message":"friend request is not pending","field":"id"}}` |
| FR10 | Must | `/users/{id}/friends` | GET | Lists accepted friends of a user. Pending requests are excluded. Results are paginated. | Anyone | `GET /users/7/friends?page=1&size=20` | **200**<br>`{"items":[{"id":2,"username":"mira_plays"}],"page":1,"size":20,"total":1}` | 1. `page=abc`.<br>2. `page=0`.<br>3. `size=500`.<br>4. Unknown user ID: 99999. | 1. **400** `{"error":{"code":400,"message":"page must be an integer","field":"page"}}`<br>2. **422** `{"error":{"code":422,"message":"page must be at least 1","field":"page"}}`<br>3. **422** `{"error":{"code":422,"message":"size must be between 1 and 100","field":"size"}}`<br>4. **404** `{"error":{"code":404,"message":"user not found","field":"id"}}` |
| FR10, FR8 | Should | `/friends/{user_id}` | DELETE | Removes an existing accepted friendship. Either friend can remove it. | Either friend | Token: user 7.<br>`DELETE /friends/2` | **204** No Content | 1. No token.<br>2. User 7 tries to remove themselves.<br>3. Unknown user ID: 99999.<br>4. No accepted friendship exists with user 6. | 1. **401** `{"error":{"code":401,"message":"authentication required","field":null}}`<br>2. **422** `{"error":{"code":422,"message":"cannot remove yourself as a friend","field":"user_id"}}`<br>3. **404** `{"error":{"code":404,"message":"user not found","field":"user_id"}}`<br>4. **404** `{"error":{"code":404,"message":"friendship not found","field":"user_id"}}` |
| FR10, FR8 | Should | `/users/{id}/follow` | PUT | Follows another user without approval. Repeating the same request does not create another record. | Logged-in player | Token: user 7.<br>`PUT /users/2/follow`<br>No body. Repeat the same request. | First request: **201**<br>`{"follower_id":7,"followee_id":2,"created_at":"2026-11-17T10:05:00Z"}`<br>Repeated request: **200**, returning the same relationship. | 1. No token.<br>2. User 7 tries to follow themselves.<br>3. Unknown user ID: 99999. | 1. **401** `{"error":{"code":401,"message":"authentication required","field":null}}`<br>2. **422** `{"error":{"code":422,"message":"cannot follow yourself","field":"id"}}`<br>3. **404** `{"error":{"code":404,"message":"user not found","field":"id"}}` |
| FR10, FR8 | Should | `/users/{id}/follow` | DELETE | Stops following another user. This does not remove an accepted friendship. | Logged-in player | Token: user 7.<br>`DELETE /users/2/follow` | **204** No Content | 1. No token.<br>2. User 7 tries to unfollow themselves.<br>3. Unknown user ID: 99999.<br>4. No follow relationship exists with user 6. | 1. **401** `{"error":{"code":401,"message":"authentication required","field":null}}`<br>2. **422** `{"error":{"code":422,"message":"cannot unfollow yourself","field":"id"}}`<br>3. **404** `{"error":{"code":404,"message":"user not found","field":"id"}}`<br>4. **404** `{"error":{"code":404,"message":"follow relationship not found","field":"id"}}` |
| FR10 | Should | `/feed` | GET | Shows recent collection changes and reviews from accepted friends and followed users. Activities are sorted newest first. | Logged-in player | Token: user 7.<br>`GET /feed?page=1&size=20`<br>User 2 has reviewed game 3. | **200**<br>`{"items":[{"type":"review","user_id":2,"game_id":3,"review_id":12,"rating":9,"occurred_at":"2026-11-17T10:08:00Z"}],"page":1,"size":20,"total":1}` | 1. No token.<br>2. `page=abc`.<br>3. `page=0`.<br>4. `size=101`. | 1. **401** `{"error":{"code":401,"message":"authentication required","field":null}}`<br>2. **400** `{"error":{"code":400,"message":"page must be an integer","field":"page"}}`<br>3. **422** `{"error":{"code":422,"message":"page must be at least 1","field":"page"}}`<br>4. **422** `{"error":{"code":422,"message":"size must be between 1 and 100","field":"size"}}` |

## 2. Database Design

These rows are intended for Haarisah's combined database design and physical ERD.

| FR | Table | Columns (type) | Keys and relationships | Constraints |
|---|---|---|---|---|
| FR10, FR8 | `friendships` | `id INTEGER`<br>`user_low_id INTEGER`<br>`user_high_id INTEGER`<br>`requested_by INTEGER`<br>`status VARCHAR(8)`<br>`created_at DATETIME` | Primary key: `id`.<br>Foreign keys: `user_low_id`, `user_high_id` and `requested_by` reference `users.id` with ON DELETE RESTRICT.<br>One record represents one pair of users. A user can appear in many friendships. | All columns NOT NULL.<br>`created_at DEFAULT CURRENT_TIMESTAMP`.<br>`CHECK(user_low_id < user_high_id)`.<br>`UNIQUE(user_low_id, user_high_id)`.<br>`CHECK(requested_by IN (user_low_id, user_high_id))`.<br>`CHECK(status IN ('pending','accepted'))`. |
| FR10 | `follows` | `follower_id INTEGER`<br>`followee_id INTEGER`<br>`created_at DATETIME` | Composite primary key: `(follower_id, followee_id)`.<br>Both IDs reference `users.id` with ON DELETE RESTRICT.<br>Each user can follow multiple users and be followed by multiple users. | All columns NOT NULL.<br>`created_at DEFAULT CURRENT_TIMESTAMP`.<br>`CHECK(follower_id <> followee_id)`.<br>Composite primary key prevents duplicate follows. |

### How the relationships work

I chose to store each friendship once rather than storing two separate records for both directions.

For example, a relationship between users 7 and 2 is stored with `user_low_id = 2` and `user_high_id = 7`, regardless of who sends the request.

The `requested_by` field records which user sent it. The other user is the recipient and is the only one allowed to accept or decline the request.

When a request is accepted, the existing record changes from `pending` to `accepted`. It does not create another row.

The `UNIQUE` constraint prevents duplicate friendships. The CHECK constraints also prevent self-friendships and invalid senders.

Following works differently. It only goes in one direction, so user 7 can follow user 2 without user 2 following them back.

The composite primary key prevents the same directed relationship from being inserted twice.

SQLite foreign key enforcement must be enabled by the shared database setup.

## 3. Individual Design Decisions

### Decision 1 – Storing friendships once

I chose to store one row for each pair of users.

The alternative was keeping two rows, one for each direction. That could cause inconsistent data if one row was updated and the other was not.

Using `user_low_id`, `user_high_id` and a UNIQUE constraint avoids duplicate relationships and keeps the data easier to manage.

### Decision 2 – Separate friendships and follows

I used two tables because these relationships work differently.

A friendship requires one user to send a request and the other to accept it. Following does not require approval and only goes in one direction.

The alternative was putting both types of relationship in one table, but that would need more complicated status checks.

The disadvantage of separate tables is that both must be considered when calculating the activity feed.

### Decision 3 – PUT for following

I chose PUT instead of POST for the following endpoint.

A follow relationship has a specific URL, and repeating the same PUT request should not create another record.

The first request returns 201 and another identical request returns 200.

The alternative was using POST and returning 409 for duplicates, but PUT is consistent with how the group handles similar operations.

### Decision 4 – Accepting and declining requests

I used PATCH for accepting requests because it updates the existing record's status.

I used DELETE for declining a pending request because declining removes the record.

The alternative was using PATCH for both operations. Separating them makes it clearer what each request does.

This is a proposed API decision and still needs to be agreed with the group.

### Decision 5 – Activity feed without an extra table

I decided to calculate the feed using the existing `collection_entries` and `reviews` tables instead of creating an activity history table.

This avoids storing the same information twice and prevents the feed from disagreeing with the current collection and review records.

The disadvantage is that the query becomes more complicated. It also cannot show every previous status change or activity that has been deleted.

If we needed a full activity history, we would have to add a separate table in the future.

## 4. Dependencies

My feature depends on Ayaan's users table, authentication and shared error handling.

The friendship and follow tables can be built as soon as the users table is available.

The activity feed also needs the `collection_entries` table from Lee and the `reviews` table from Zeeshan.

Victor will merge the database models and provide the seed data needed to test the endpoints.

The exact response fields, messages and example user IDs will be checked against the agreed implementation.

## 5. Planned Testing

For Task 6, the main tests will cover:

- Sending, accepting and declining friend requests.
- Preventing duplicate requests and self-friendships.
- Making sure only the recipient can accept or decline.
- Checking that pending requests do not appear in accepted friends lists.
- Removing an accepted friendship.
- Following and unfollowing users.
- Preventing duplicate follows and self-following.
- Returning feed items in the correct order.
- Making sure activity is not duplicated when someone is both a friend and followed.
- Checking pagination and invalid values.
- Confirming that rejected write requests do not change the database.

Every Must endpoint will need a successful Bruno request and at least two failure requests.

For rejected writes, I will check the relevant data before and after the request. Database constraints will also be checked directly.

Automated pytest tests will be added when the shared test setup is available.

These are planned tests. Results will only be recorded after the backend is implemented and tested.

## 6. Points to Confirm

The team still needs to agree the final request format for accepting friends, particularly `{"action":"accept"}`.

The proposed PUT follow and DELETE decline endpoints need to match the group's final inventory.

Ayaan's shared authentication and error-handling interfaces will be used during implementation.

The example IDs and response fields must be checked against Victor's final seed data.

Once these points are confirmed, the Task 6 implementation and Bruno tests can follow this design.
