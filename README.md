# Freight Desk

Week 1 of the Aventis-Shipping freight SaaS project. Run a private shipment register for two fictional freight forwarders. Owners create workspaces, invite colleagues and assign roles. Staff can open jobs and download the sample booking summaries their company owns.

## Run on Windows

1. Install Python 3.10 or newer with pip. Python 3.12 was used for verification.
2. Extract the project ZIP into a folder you can write to. Open the folder containing **Start_Aventis.bat**.
3. Double-click **Start_Aventis.bat**. The first run uses the internet to install dependencies. Keep the terminal open while using the app.
4. Open **http://127.0.0.1:8000/**. Choose **Create a workspace**, or open **.local-data/demo-accounts.txt** in the extracted folder and use one of the generated email/password pairs. The file lists a company and role beside each account.

On macOS or Linux, run `python3 start_local.py`. To use a different port, run `python start_local.py --port 8010`. To prepare a fresh database without demo users, run `python start_local.py --setup-only --no-demo` and keep passing `--no-demo` on subsequent launches. Ctrl+C stops the server. Relaunching preserves your local jobs and passwords.

## Try the first milestone

1. Sign in as the owner of **Tide Ledger Forwarding**. Its six fictional jobs use references starting with **TL**. Search for **Genoa** to find job **TL-26-0003**. Open its booking summary or export the filtered register.
2. Open **Team**, enter a colleague’s email and choose a role. Copy the invitation into a private browser window. A new user sets a password and accepts. An existing user signs in to the invited account before accepting. The invitation expires in seven days and can be revoked. Localhost invitation links work on the same computer.
3. Sign in as the owner of **Quay Finch Logistics** in a different browser session. Its six jobs use **QF** references. A search for **TL-26-0003** returns no rows. Pasting Tide Ledger’s private job or document URL into this session returns 404.
4. For your own workspace, select **Create a workspace** on the sign-in screen. Check **Include a fictional shipment to explore** for a starting example. Owners and operations staff can also add a manual booking.

| Company role | Read jobs and booking summaries | Create jobs | Export register | Invite staff and change roles |
| --- | --- | --- | --- | --- |
| Owner | Yes | Yes | Yes | Yes |
| Operations | Yes | Yes | Yes | |
| Sales | Yes | | | |
| Documentation | Yes | | | |
| Finance | Yes | | Yes | |

## Database and tests

The zero-setup desktop demo uses SQLite. For PostgreSQL, create a dedicated database and a user that owns it. Set the following environment variables in the shell that launches the app. [.env.example](.env.example) documents the settings. The launcher reads the process environment.

```powershell
$env:FREIGHT_DB = "postgres"
$env:PGHOST = "127.0.0.1"
$env:PGPORT = "5432"
$env:PGDATABASE = "freight"
$env:PGUSER = "freight_app"
$env:PGPASSWORD = Read-Host "Local PostgreSQL password" -MaskInput
py -3 start_local.py
```

The masked prompt above requires PowerShell 7.1+. With Windows PowerShell 5.1, set the password for the current shell with `$env:PGPASSWORD = (Get-Credential -UserName freight_app -Message "Local database sign-in").GetNetworkCredential().Password`.

To run the suite from the repository root after setup on Windows:

```powershell
.\.venv\Scripts\python.exe manage.py test -v 2
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

On macOS or Linux, use `.venv/bin/python` in place of the Windows executable. PostgreSQL tests create and remove a separate test database. Give the **development test user** permission to create databases. To reset a local user’s password, run `manage.py changepassword EMAIL` with the virtual environment’s Python.

## Data model and API

A membership connects one user and one company and carries the role for that company. Job references are unique inside a company. Each booking summary belongs to exactly one job. Every workspace request resolves the signed-in user’s membership before retrieving company records. Invitation records store a digest of the single-use token, its expiry, and its acceptance or revocation time.

| Endpoint | Behavior |
| --- | --- |
| `GET /api/v1/companies/{company_id}/jobs/` | Session-authenticated JSON register. Optional `q` searches job reference, customer and ports. Optional `status` accepts `booked`, `in_transit` or `arrived`. |
| `GET /api/v1/companies/{company_id}/jobs/{job_id}/` | Reads a single job in the same workspace. |
| `GET /w/{company_id}/jobs/export.csv` | Applies the same filters and checks the caller’s export permission. |
| `GET /w/{company_id}/jobs/{job_id}/files/{document_id}/` | Checks the workspace, job and document on every download. |

A user can see their workspace UUID in the register URL. Sample ETAs are fixed, date-only estimates. Manual jobs are labelled separately. Documents in this release are small private text booking summaries.

See [PROGRESS.md](PROGRESS.md) for the verification record, delivery status and the next milestone.
