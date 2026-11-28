# Free Cloudflare Pages sessions

The Pages project serves the participant guide and sample file at all times. During a session the same address forwards the studio, uploads, experiment progress and PDF downloads to this laptop. A new tunnel needs a new deployment, but participants keep the same Pages address. The session origin expires after six hours.

This project's [participant address](https://xai-stability-studio.pages.dev/session) is already published. For the next group, go straight to **Open a test session**. If Wrangler reports that the login expired, run `rtk proxy npx.cmd --yes wrangler@4 login` in your own PowerShell window and approve the browser prompt before publishing.

## First deployment

The existing GitHub repository deploys changes under `hosting/pages/` and the participant CSV from `main` through **Deploy Cloudflare Pages**. You can also run that workflow manually in GitHub Actions. It uses the repository secret `CLOUDFLARE_API_TOKEN` (Account → Cloudflare Pages → Edit) and the variable `CLOUDFLARE_ACCOUNT_ID`. Session origins are managed from the laptop. To serve a new version of the Next.js or Python app, update the laptop checkout and restart the session using the steps below.

From the project folder in PowerShell, sign in to the account on the free plan. Create a new project once. If the name is unavailable, choose an available name and pass it as `-Project` whenever publishing.

```powershell
rtk proxy npx.cmd --yes wrangler@4 login
rtk proxy npx.cmd --yes wrangler@4 pages project create xai-stability-studio --production-branch main --force
rtk proxy powershell -ExecutionPolicy Bypass -File hosting/publish-session.ps1
```

Open the production address reported by Cloudflare and append `/session`. The guide and CSV work while the studio is offline.

## Open a test session

Keep these three terminals open. Run the first command block from the project root, the second from `frontend`, and the third from the project root. The dependency setup for a new machine is in the [project README](../README.md).

**1. Start the experiment service using a separate directory for study sessions.**

```powershell
$env:XSS_DATA_DIR = Join-Path $env:LOCALAPPDATA 'XAI-Stability-Study'
$env:XSS_EXPOSE_HISTORY = '0'
rtk proxy .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

**2. Start the web app.** Build it again after changing the interface.

```powershell
rtk npm run share:build
rtk npm run share:start
```

**3. Start the tunnel.** This uses the verified Cloudflare executable downloaded for this workspace. If Windows clears the temporary folder, install the official cloudflared client and use its executable path instead.

```powershell
rtk proxy "$env:TEMP\capstone-cloudflared.exe" tunnel --url http://127.0.0.1:3000
```

**4. In a fourth terminal at the project root**, replace the example origin with the exact HTTPS address printed in terminal three.

```powershell
rtk proxy powershell -ExecutionPolicy Bypass -File hosting/publish-session.ps1 -Origin https://replace-with-current-tunnel.trycloudflare.com
```

On a second device, open the production Pages address, download the sample, and check that the Datasets screen loads. Use the [invitation and task prompts](../docs/usability/invitation.md). Keep the laptop awake. Work with one friend at a time.

## Close the session

Stop the tunnel with Ctrl+C. Publish again without an origin to take the studio offline immediately at the production address. Stop the two app servers when the final run has finished.

```powershell
rtk proxy powershell -ExecutionPolicy Bypass -File hosting/publish-session.ps1
```
