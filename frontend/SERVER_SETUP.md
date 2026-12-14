# Run the frontend and Flask locally

This setup runs the frontend and API together on `127.0.0.1:5000`. It loads the seed data into a disposable in-memory SQLite database. Stopping the server discards your changes and leaves the project's database untouched.

## 1. Open PowerShell in the project folder

Open the repository folder in VS Code and choose **Terminal → New Terminal**. Use PowerShell. The current folder should contain `app`, `frontend`, `requirements.txt` and `seed.py`.

If you already have the project's `.venv` and dependencies, go to step 2. Otherwise, install Python 3.13 and run these commands.

```powershell
py -3.13 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 2. Start the local test server

Copy the whole block into PowerShell. Keep that terminal open once Flask prints `Running on http://127.0.0.1:5000`.

```powershell
@'
from pathlib import Path
from secrets import token_urlsafe

from app import create_app
from app.extensions import db
from seed import seed

app = create_app({
    "SECRET_KEY": token_urlsafe(40),
    "SQLALCHEMY_DATABASE_URI": "sqlite://",
})
app.static_folder = str(Path("frontend").resolve())

with app.app_context():
    db.create_all()
    seed()
    db.session.commit()

app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False, threaded=False)
'@ | & .\.venv\Scripts\python.exe -
```

## 3. Open the website

Paste the address into the browser's address bar and press Enter. Use the same tab for sign-in and collection testing.

| Page | Address |
| --- | --- |
| Browse | [Open Browse](http://127.0.0.1:5000/static/index.html) |
| Register | [Create a test account](http://127.0.0.1:5000/static/register.html) |
| Sign in | [Open Sign in](http://127.0.0.1:5000/static/login.html) |
| My Collection | [Open My Collection](http://127.0.0.1:5000/static/collection.html) |

## 4. Test Browse and My Collection

1. Open **Browse**. The seed contains 20 games. Search for `Hades` with genre **RPG** and platform **Switch**. Open the case and check that PC and Switch both show a release date.
2. Register a test account, then sign in. Refresh **My Collection** to check that you stay signed in.
3. Click **Browse games**, open **Hades**, select **Wanted** and click **Save to My Collection**.
4. Open **My Collection**, change Hades to **Played** and save. Filter by **Played** and check that Hades appears once. Remove it, then select **All** to check that your collection is empty.

To skip registration, sign in with the seeded account `sam@example.com` and password `correct-horse-42`. This account starts with two saved games. After removing Hades, those two games should remain.

## 5. Test ratings and reviews

1. On a fresh server, open **Hades**. Its two seeded reviews give an average of **7.0/10**. Anyone can read them.
2. Sign in with a new account or the Sam account above. Open **Hades**, choose **10**, enter some text and click **Post review**. The average should change to **8.0/10** across three reviews.
3. Change your rating to **4**, clear the optional text and click **Update review**. You should see **6.0/10** and still have three reviews.
4. Click **Delete review** and confirm. The original two reviews and **7.0/10** average should return. Sign out and check that the review form disappears.

## Optional automated checks

If you have Node.js 20 or later, run `node --test frontend/tests/client.test.mjs` from the repository folder to check the browser client's API handling. The website itself needs no Node.js installation or build step.

## If the page does not load

- **Connection refused.** Check that the PowerShell terminal is still running Flask and that the browser address uses the same port Flask printed.
- **Port 5000 is already in use.** Stop the earlier test server with **Ctrl+C** in its terminal, then rerun the startup block.
- **404 for a page under `/static`.** Use the startup block above. It points Flask's static-file serving to the frontend folder.
- **Only Hades appears.** Open the [full catalogue](http://127.0.0.1:5000/static/index.html) without the optional local `?testGameId=3` parameter.
- **Sample cards appear.** Opening the HTML file directly gives a read-only preview. Use the HTTP link above for real data and collection changes.
- **An account is missing after restarting.** Sign out of the old browser session and register a new test account.

Press **Ctrl+C** in the PowerShell terminal when you finish.
