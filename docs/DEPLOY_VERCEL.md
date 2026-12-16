# Host Magetech School Reports on Vercel (multi-school, free `*.vercel.app` domain)

This puts the app online **without your computer being on**. The home page is a landing page where
a school can create its own workspace; every school then lives at its own path,
`https://<project>.vercel.app/s/<school-code>/`, with its **own password** and its **own data** in a
**private Vercel Blob store**. New schools start blank and go through the setup wizard; schools
cannot see or change each other's data.

You get a free, stable address such as `https://magetech-school-report-skills.vercel.app`, with no
server to rent and no domain to buy.

> Vercel does not sell domain names. The free address is the `*.vercel.app` subdomain of your
> project. To use your own domain (for example `reports.yourschool.com`) you buy it from any
> registrar (for example Cloudflare Registrar) and add it to the project in Vercel; see the last
> section.

## What you need (all free)

1. A **Vercel account** — sign up at <https://vercel.com/signup> (GitHub, Google or email).
2. **Node.js** on your computer (`node --version` should be 18 or newer).
3. This repository folder on your computer.

The Vercel CLI is run with `npx` — nothing to install globally.

## Steps

Open a terminal in the repository folder (`C:\Users\PC\Desktop\magetech-school-report-skills`).

### 1. Log in and link the project

```bash
npx vercel login
npx vercel link
```

`vercel login` opens the browser to confirm your account (or prints a device link to open).
`vercel link` asks a few questions: create a **new project** (for example
`magetech-school-reports`), choose the current folder as the root, and accept the defaults.
Vercel detects FastAPI from `pyproject.toml`/`requirements.txt` and uses the root `app.py` entry
point; `vercel.json` sets the function timeout to 300 seconds.

### 2. Create a private Blob store and connect it

```bash
npx vercel blob create-store magetech-files --access private --yes
```

**It must be a private store** — school files and pupil data must never be in a public store.
Connecting it with `--yes` adds `BLOB_STORE_ID` and the Vercel OIDC token to the project, so the
app authenticates automatically on Vercel. (Dashboard alternative: **Storage → Create → Blob →
set access to Private → Connect to project**.)

Check it is connected:

```bash
npx vercel env ls
```

You should see `BLOB_STORE_ID` (or a `BLOB_READ_WRITE_TOKEN`).

### 3. Deploy

```bash
npx vercel --prod
```

The command prints the deployment address. Open `https://<project-name>.vercel.app`:

- A new school: **Set up your school** → school name, school code (the link's last part), email,
  password → **Create my school workspace** → the setup wizard opens on
  `/s/<school-code>/`.
- A school that already exists: **Open your school** → school code → its login page → its
  password.

No `MAGETECH_WEB_PASSWORD` environment variable is needed for this multi-school portal: each
school chooses its own password at signup. (If the variable is present from an older deployment it
is ignored by the portal.)

Alternative: push the repository to GitHub and import it in the Vercel dashboard; every push to
`main` then deploys automatically. Connect the private Blob store in the project first.

## How it works

- **Landing page** at `/`: "Set up your school" (self-signup) and "Open your school" (school code).
- **School address:** `/s/<school-code>/` (for example `/s/fahad-memorial/`). Opening it without a
  session goes to `/s/<school-code>/login`; after the password it opens that school's workspace.
- **Own password per school:** the password hash and session secret live in the school's own
  workspace (`schools/<code>/.web-auth.json`); a login cookie is scoped to `/s/<code>/` and signed
  with that school's secret. Schools cannot open or change each other's data.
- **Own data per school:** files live in the private Blob store under `schools/<code>/`
  (`school.config.json`, `assets/`, `output/`, `pdf/`, `.web-auth.json`). The list of schools is
  `registry.json` in the same private store (name, email, code, created date — no passwords).
- **How sync works:** around every request the app copies that school's folder from Blob to a
  temporary local folder, runs the normal report engine, uploads only changed files and removes
  deleted ones, then sends the response. Unchanged reads do not re-upload. Reads bypass Vercel
  Blob's cache (`?cache=0` on the private delivery URL), so a just-written file, the school list
  or a new password is visible on every instance immediately rather than after up to 60 seconds.
- **New schools start blank** (no school setup): the normal setup wizard opens, then they add
  pupils and create their files.
- **Signup rules:** school code 3–40 lower-case letters/numbers/dashes (suggested from the school
  name, editable), valid email, password of 8+ characters, unique code (409 if taken), reserved
  words refused. At most 10 new schools per connection per 10 minutes, and a total cap
  (`MAGETECH_MAX_SCHOOLS`, default 500).
- **Do not have two people save in the same school at the exact same instant.** Two serverless
  instances can overwrite the same file (last write wins). The page shows busy states while it
  works; wait for "Done" before another person saves. Different schools do not affect each other.
- **First request after a cold start** can take a few extra seconds while the app warms up and
  reads the Blob store.
- **PDF printing** needs LibreOffice, which Vercel does not provide: the PDF button will say so.
  Report cards and broadsheets still download as Excel and Word files and print from Excel.
- **Logos:** uploads are shrunk in the browser; Vercel limits one request body to about 4.5 MB, so
  a huge original photo may be refused even though the local app accepts 10 MB. Save it as a
  smaller PNG/JPG if that happens.
- **Backups:** each school can use **Download all (ZIP)** in the app; the Vercel dashboard's Blob
  store lists every stored file.
- **Forgot a school's password:** there is no self-service reset yet. Keep the password safe when
  signing up; a hosted reset is on the roadmap.
- **Limits:** the free Hobby plan has monthly usage limits (function CPU/memory, fast data
  transfer, Blob storage and operations). One school's files are only a few megabytes, so normal
  use is far below them; check the Vercel dashboard → Usage if you share widely. Check Vercel's
  fair-use terms if you run it as a paid service for many schools (the Pro plan removes the Hobby
  limits).

## Upgrading from the single-school deployment (1.4.x)

Nothing to do by hand. On first use the old `workspace/` folder in the Blob store is moved to
`schools/<code>/` and registered as a school, keeping its setup, logo, files and the old password.
The code is made from the first two words of the school name: **Fahad Memorial International
School, Bachirawa Kano** becomes **`fahad-memorial`**, so its new address is
`https://<project>.vercel.app/s/fahad-memorial/`. The old root address now shows the landing page.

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
| "School not found" for a school code | Check the code in the link; the "Open your school" box on the landing page checks a code. The code is what you chose at signup. |
| "The school list / cloud workspace could not be read" | The private Blob store is not connected or its token is missing. Check `npx vercel env ls` and that the store's access is **Private**, then redeploy. |
| Signup says the school code is taken | Choose another code; the link is `/s/<code>/`. |
| A school's login says the password is not correct | Use the password chosen at signup for that school (each school has its own). |
| Build fails installing Python packages | Check the deploy log; `pyproject.toml` lists fastapi, python-multipart, openpyxl, python-docx, pillow and vercel. A transient install failure usually clears on redeploy. |
| "Invalid host header" | You added a custom domain but did not put it in `MAGETECH_ALLOWED_HOSTS` (see above). |
| Changes seem to revert | Avoid two people saving in the same school at the same moment; wait for "Done". |

## What was tested here, and what was not

- Tested locally (`tests/test_portal.py`, `tests/test_cloud.py`, `tests/test_auth.py`): landing
  page + signup, blank school workspace at `/s/<code>/`, per-school cookie path, setup/build under
  the school's own prefix, two schools isolated (cookies, passwords and data do not cross), a
  fresh instance (cold start, new local folder) keeping password/logo/workbook, the legacy
  `workspace/` migration keeping the old password, signup validation/duplicate codes, relative UI
  API paths, host filter, and the single-school cloud sync/failure paths — all with a fake private
  Blob store.
- Verified on the live Vercel deployment (owner's account, project `magetech-school-report-skills`,
  private store `magetech-files`): the landing page, the automatic move of the old single-school
  `workspace/` folder to `/s/fahad-memorial/` with its old password, Fahad login and files, a real
  self-signup of a temporary school (blank state, setup saved, class files built, wrong password
  refused, and its cookie/password refused on Fahad), and isolation between the two schools. The
  temporary school was removed afterwards. The live signup also exposed the Blob read-cache delay
  fixed in 2.0.1.
- Still untested on a live deployment: PDF printing (LibreOffice is not available on Vercel), a
  custom domain, and heavy concurrent use. A school's password reset and email verification do
  not exist yet.
