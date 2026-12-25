# Verification

Use only a disposable opsdesk_test schema. Pytest drops the test tables and replays the migration. Stop browser tests first. From backend with the virtual environment active, set the dedicated test credential in PowerShell.

```powershell
$env:TEST_DB_PASSWORD = (Get-Credential -UserName opsdesk_test -Message 'Test database').GetNetworkCredential().Password
python -m pytest -q
$env:BROWSER_TEST_PASSWORD = (Get-Credential -UserName browser -Message 'Temporary test password, 12+ characters').GetNetworkCredential().Password
python browser_test.py
```

The browser backend uses port 5001, temporary uploads and three reserved browser accounts. It updates those accounts in the test schema. In a second terminal under frontend, enter the same temporary browser password.

```powershell
$env:BROWSER_TEST_PASSWORD = (Get-Credential -UserName browser -Message 'Temporary test password').GetNetworkCredential().Password
npm test
npm run build
npx playwright install chromium
npm run e2e
```

Playwright launches Vite on 5174 and checks the test schema marker before login. Stop the temporary API after the run. Clear the test environment variables or close both terminals.

For manual acceptance, use the checklist in section 14 of the local plan. Check keyboard navigation and small screens, duplicate inputs, expired cookies, each role's dashboard, concurrent changes, and file access after reassignment. With a persistent local upload directory verify downloads after restarting both servers. During a controlled database interruption check that readiness returns 503, liveness remains available and requests recover after restart. Follow the separate recovery drill in database.md.

## Windows verification launcher

After Start-OpsDesk.cmd provisions the accounts, run Verify-OpsDesk.cmd. It creates a temporary Python environment and frontend workspace, installs dependencies, runs pip check, Vitest and the build, then runs pytest, Chromium and Playwright. The launcher writes verification.log in the project root. This file is ignored by Git.

The tests reset opsdesk_test. They check the migration revision and seed counts, log in from a fresh Python process to retrieve a ticket and file, simulate a database exception and check readiness, recovery and correlated logs. The outage test leaves XAMPP running. The recovery drill dumps the disposable fixture and copies private files. It creates an empty opsdesk_test_restore schema, imports the dump there, checks the database name, history and downloaded bytes, then drops only the schema created for that run. A pre-existing restore schema stops the drill. Set XAMPP_MYSQL_BIN if mysql.exe and mysqldump.exe are outside C:\xampp\mysql\bin.

For an additional rendering check with Node 22.15+ and frontend dependencies installed, run `node tests/render.mjs` from frontend. This does not require a database. Keep a separate rehearsal for real development data as described in database.md.
