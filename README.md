# OpsDesk

Local IT support portal for employees, engineers and administrators. See [implementation status](CHECKLIST.md), [database and recovery](docs/database.md), [API](docs/api.md) and [tests](docs/testing.md). The original Step 1 plan is stored as [plan (1).md](plan%20%281%29.md).

## Daily use after setup

Leave MySQL running in XAMPP. Run these commands from the repository root in a Windows PowerShell terminal. The manager uses the existing Windows virtual environment, backend/.env and local Vite package. It never runs installation, migration, seed or test commands.

| Action | Windows PowerShell | WSL Bash with Windows executable interop |
|---|---|---|
| Start or reuse | `.\opsdesk.cmd start` | `./opsdesk start` |
| Check services | `.\opsdesk.cmd status` | `./opsdesk status` |
| Stop managed services | `.\opsdesk.cmd stop` | `./opsdesk stop` |
| Restart managed services | `.\opsdesk.cmd restart` | `./opsdesk restart` |

Open [OpsDesk](http://127.0.0.1:5173) after the command reports success. The manager checks Flask liveness, database readiness, the React entry point and the expected signed-out response through the Vite proxy. Logs are under backend/instance/manager. If the Codex sandbox blocks Windows interop, use Windows PowerShell. Both servers run on Windows alongside XAMPP.

The manager reuses healthy external services. It stops only its own workers. To transfer control from Start-OpsDesk.cmd, use Ctrl+C in the original launcher window once, then run the manager's start command. Stop and restart leave XAMPP running.

## Windows quick start for the existing empty opsdesk database

Start MySQL in XAMPP. With Python 3.12 or 3.13, Node 22.12+ and npm installed, double-click **Start-OpsDesk.cmd**. The local, ignored backend/.env.setup contains the supplied DATABASE_URL. A fresh checkout needs that file with a local SQLAlchemy mysql+pymysql URL for the XAMPP administrator at 127.0.0.1 port 3306 and database opsdesk.

The launcher installs dependencies, checks for existing tables and accounts, creates separate local runtime, migration and test accounts, creates opsdesk_test and applies the migration. Enter the initial administrator email and password when prompted. The launcher runs seed, checks health, starts Flask and Vite and checks the database, frontend and protected API through Vite before opening the browser. Keep the launcher window open. Press Ctrl+C to stop both services. If startup fails, check the terminal and the last lines of startup.log in the project root. Reuse the launcher with the generated backend/.env and backend/.env.accounts intact. Keep all three dotenv files private. Root is used only for provisioning. Protect the XAMPP root account with a password and keep it local.

Run **Verify-OpsDesk.cmd** after setup. This resets the disposable opsdesk_test tables, runs pytest, component tests and the production build, installs Playwright Chromium and runs browser tests on ports 5001 and 5174. Keep the test database free of real data. The manual procedure below is an alternative for existing installations.

## Manual Windows setup

Use Python 3.12 or 3.13, Node 22.12+ and XAMPP. Start MySQL in XAMPP and Apache for phpMyAdmin. Follow the [database setup](docs/database.md) first. Run these commands in PowerShell from the project root.

```powershell
Set-Location backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env -NoClobber
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Edit backend/.env locally. Set JWT_SECRET_KEY to the generated value and DB_PASSWORD to the opsdesk_app password. Quote special values using dotenv syntax. Keep APP_ENV=development for local HTTP only. The default private upload path is relative to backend. Keep it outside frontend and Apache document roots.

Run the migration with temporary credentials. Removing these process variables restores the runtime settings from .env on the next launch.

```powershell
$env:DB_USER = 'opsdesk_migrate'
$env:DB_PASSWORD = (Get-Credential -UserName opsdesk_migrate -Message 'Migration password').GetNetworkCredential().Password
try {
    python -m flask --app app db upgrade
    if ($LASTEXITCODE -eq 0) { python -m flask --app app seed }
} finally {
    Remove-Item Env:DB_USER, Env:DB_PASSWORD
}
python -m flask --app app run --port 5000
```

Seed prompts for the first admin email and a 12–256 character password. Repeating seed preserves existing accounts. In a second PowerShell window from the project root run

```powershell
Set-Location frontend
npm install
npm run dev
```

Open [OpsDesk](http://localhost:5173) and use this same hostname throughout. Check [database readiness](http://127.0.0.1:5000/health/ready) for connectivity. Sign in as administrator and create employee and engineer accounts under Users. Use separate browser profiles for simultaneous logins. Create a ticket as employee, assign it from All tickets as admin, start and resolve from Assigned to me as engineer and confirm or reopen from My tickets as employee.

To restart, start XAMPP MySQL, reactivate the virtual environment and repeat only the two server commands. Keep the JWT secret stable across restarts. No cloud services are used.
"# -OpsDesk" 
