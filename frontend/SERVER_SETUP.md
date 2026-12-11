# Run the frontend and Flask locally

This setup runs the frontend and API together on `127.0.0.1:5000`. It seeds a disposable in-memory SQLite database. Stopping the server discards test accounts and collection changes.

## 1. Open PowerShell in the project folder

```powershell
Set-Location -LiteralPath 'C:\Users\leewh\OneDrive\Desktop\backend-project'
```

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
| Live game test | [Open the Hades test shelf](http://127.0.0.1:5000/static/index.html?testGameId=3) |

## 4. Test the collection

1. Register a test account, then sign in. Refresh My Collection and check that the same tab keeps you signed in.
2. Click **Browse games**, then **Open a live test game**. Open **Hades**, select **Wanted**, and click **Save to My Collection**.
3. Go to **My Collection**, change Hades to **Played**, and save. Use the status filter to find it, then remove it.

The live test shelf requests game ID 3 from the seeded database. Change `testGameId=3` to `testGameId=1` or `testGameId=2` to try another seeded game. The normal Browse page shows sample cards while the full catalogue list route, `GET /games`, is pending.

## If the page does not load

- **Connection refused.** Check that the PowerShell terminal is still running Flask and that the browser address uses the same port Flask printed.
- **Port 5000 is already in use.** Stop the earlier test server with **Ctrl+C** in its terminal, then rerun the startup block.
- **404 for a page under `/static`.** Use the startup block above. It points Flask's static-file serving to the frontend folder.
- **Save is unavailable on a sample card.** Use **Open a live test game** in your signed-in tab.
- **An account is missing after restarting.** Sign out of the old browser session and register a new test account.

Press **Ctrl+C** in the PowerShell terminal when you finish.
