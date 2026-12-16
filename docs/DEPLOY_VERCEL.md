# Host Magetech School Reports on Vercel (free `*.vercel.app` domain)

This puts the web app online **without your computer being on**: the app runs on Vercel and the
school workspace (school config, logo, pupils, Excel/Word files, PDFs and the password file) is
kept in a **private Vercel Blob store** instead of a folder on your PC. You get a free, stable
address such as `https://magetech-school-reports.vercel.app`, protected by one shared access
password. No server to rent and no domain to buy.

> Vercel does not sell domain names. The free address is the `*.vercel.app` subdomain of your
> project. To use your own domain (for example `reports.yourschool.com`) you buy it from any
> registrar (for example Cloudflare Registrar) and add it to the project in Vercel; see the last
> section.

## What you need (all free)

1. A **Vercel account** — sign up at <https://vercel.com/signup> (GitHub, Google or email).
2. **Node.js** on your computer (you already have it; `node --version` should be 18 or newer).
3. This repository folder on your computer.

The Vercel CLI is run with `npx` — nothing to install globally.

## Steps

Open a terminal in the repository folder (`C:\Users\PC\Desktop\magetech-school-report-skills`).

### 1. Log in and link the project

```bash
npx vercel login
npx vercel link
```

`vercel login` opens the browser to confirm your account. `vercel link` asks a few questions:
create a **new project** (for example `magetech-school-reports`), choose the current folder as the
root, and accept the defaults. Vercel detects FastAPI from `requirements.txt` and uses the root
`app.py` entry point; `vercel.json` sets the function timeout to 300 seconds.

### 2. Create a private Blob store and connect it

```bash
npx vercel blob create-store magetech-files --access private --yes
```

**It must be a private store** — report files and pupil data must never be in a public store.
Connecting it with `--yes` adds `BLOB_STORE_ID` and the Vercel OIDC token to the project, so the
app authenticates automatically on Vercel. (Dashboard alternative: **Storage → Create → Blob →
set access to Private → Connect to project**.)

Check it is connected:

```bash
npx vercel env ls
```

You should see `BLOB_STORE_ID`. If you only see a `BLOB_READ_WRITE_TOKEN`, that also works.

### 3. Set the access password

```bash
npx vercel env add MAGETECH_WEB_PASSWORD production
```

Paste the shared password when asked (8 or more characters). Do the same for `preview` if you
want preview deployments to work. Dashboard alternative: **Project → Settings → Environment
Variables → add `MAGETECH_WEB_PASSWORD`**.

**Why here and not on the page?** On the public internet the first-run "create password" screen is
deliberately disabled (only the computer running the app on localhost may create the first
password, so a stranger cannot claim a new deployment). On Vercel the password therefore comes
from this environment variable. Change it by editing the variable and redeploying; everyone will
be asked to sign in again.

### 4. Deploy

```bash
npx vercel --prod
```

The command prints the deployment address. Open `https://<project-name>.vercel.app`, enter the
password, and the full workspace loads (setup, pupils, files). The first request can take a few
extra seconds while the app warms up and reads the Blob store.

Alternative: push the repository to GitHub and import it in the Vercel dashboard; every push to
`main` then deploys automatically. Set the two environment variables (`MAGETECH_WEB_PASSWORD` and
the Blob store) in the project first.

## How it behaves

- **Always on.** Vercel serves the app; your PC can be off. Files live in the private Blob store
  and survive restarts and redeployments. The link stays the same.
- **One shared password, one shared school.** Same as the local app: everyone with the link and
  password sees and edits the same workspace. Use one Vercel project per school.
- **How sync works.** Around every request the app copies the workspace from the private Blob
  store to a temporary folder, runs the normal report engine, then uploads only the files that
  changed (and removes deleted ones). Unchanged files are not re-uploaded.
- **Do not have two people save at the exact same instant.** Two serverless instances can
  overwrite the same file (last write wins). The page shows busy states while it works; wait for
  "Done" before another person saves.
- **First run on a fresh store** starts empty (no school setup). Fill in **School setup**, save,
  then create the class files as usual. To move an existing school from your PC, first set the
  password on Vercel, then open the app and add the setup and pupils again (or copy the files
  into the Blob store using the Vercel dashboard/CLI); there is no automatic upload of your local
  `magetech_workspace/`.
- **PDF printing** needs LibreOffice, which Vercel does not provide: the PDF button will say so.
  Report cards and broadsheets still download as Excel and Word files and print from Excel.
- **Logos:** uploads are shrunk in the browser; Vercel limits one request body to about 4.5 MB, so
  a huge original photo may be refused even though the local app accepts 10 MB. Save it as a
  smaller PNG/JPG if that happens.
- **Backups:** use **Download all (ZIP)** in the app, or the Vercel dashboard's Blob store, which
  lists every stored file.
- **Limits:** the free Hobby plan has monthly usage limits (function CPU/memory, fast data
  transfer, Blob storage and operations). A single school's files are only a few megabytes, so
  normal use is far below them; check the Vercel dashboard → Usage if you share widely. The
  function timeout is set to 300 seconds (the Hobby maximum); building many arms on a very slow
  day could take a while. Check Vercel's fair-use terms if you run it as a paid service for many
  schools (the Pro plan removes the Hobby limits).

## Using your own domain later

1. Buy a domain at any registrar (Cloudflare Registrar sells at cost; Vercel does not sell
   domains).
2. In Vercel: **Project → Settings → Domains → Add**, enter the domain, and follow the DNS
   instructions (Vercel shows the exact record to create at your registrar).
3. Add the hostname to the app's allow-list: `npx vercel env add MAGETECH_ALLOWED_HOSTS production`
   → enter `reports.yourschool.com` (comma-separate several names).
4. Redeploy: `npx vercel --prod`. The old `*.vercel.app` address also keeps working.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Login page says "The owner has not set the access password yet" | `MAGETECH_WEB_PASSWORD` is missing (or the store is not connected). Add the variable, then redeploy. |
| "The cloud workspace could not be read/ saved" | The Blob store is not connected or its token is missing. Check `npx vercel env ls` and the store's access is **Private**, then redeploy. |
| Build fails installing Python packages | Check the deploy log; `requirements.txt` lists fastapi, python-multipart, openpyxl, python-docx, pillow and vercel. A transient install failure usually clears on redeploy. |
| "Invalid host header" | You added a custom domain but did not put it in `MAGETECH_ALLOWED_HOSTS` (step 3 above). |
| Files missing after a redeploy | Files are in Blob, not in the deployment. Check you linked the same project/store and are opening the deployment that has `BLOB_STORE_ID` connected. |
| Changes seem to revert | Avoid two people saving at the same moment; wait for "Done". |

## What was tested here, and what was not

- Tested locally (`tests/test_cloud.py`): the pull → run → push cycle with a fake in-memory Blob
  store, including a **fresh instance** (cold start with an empty local folder) reading the same
  password, logo, setup, workbook and pupils; deletion of replaced files; no re-upload on reads;
  clean 503/500 messages when storage fails; and the Vercel host allow-list.
- Not tested here: a real deployment to Vercel (no Vercel account/CLI login in the build
  environment) and the real `vercel.blob` SDK against a live private store. The Python SDK calls
  used are `query_blobs`, `get_blob`, `put_blob` (private access, overwrite, cache age 0) and
  `delete_blob`. If Vercel's deploy log or the first request shows an SDK error, copy the message
  and it can be fixed quickly.
