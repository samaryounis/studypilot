# Deploying StudyPilot (free tiers)

| Piece | Host | What it holds |
|---|---|---|
| Database, file storage, sign-in | **Supabase** | Postgres + pgvector, a private `materials` bucket, email sign-in |
| API (`backend/`) | **Render** (free web service, Docker) | FastAPI; runs migrations on every start |
| Website (`web/`) | **Vercel** (Hobby) | Next.js |

Secrets go only into the hosts' dashboards, never into git or chat.

## 1. Supabase

1. Create a project (save the database password in a password manager).
2. **Connect** (top bar) → **Session pooler** → copy the URI. Replace
   `[YOUR-PASSWORD]` and add `?sslmode=require` at the end. This is `DATABASE_URL`.
   (The session pooler works over IPv4, which Render needs.)
3. **Project Settings → API Keys**: note the **publishable** key (for the
   website) and create/copy a **secret** key (for the API only).
4. **Project Settings → Data API**: note the project URL, `https://<ref>.supabase.co`.

Tables are created by the API's migrations on its first start. Every table has
Row Level Security on with no policies, so Supabase's public Data API cannot
read or change them; only the API (the tables' owner) can.

## 2. Render (API)

1. **New → Blueprint**, pick this repository. Render reads `render.yaml`.
2. Fill in the secret values:

| Variable | Value |
|---|---|
| `DATABASE_URL` | the session pooler URI from step 1.2 |
| `SUPABASE_URL` | `https://<ref>.supabase.co` |
| `SUPABASE_SECRET_KEY` | the secret key |
| `GOOGLE_API_KEY` | your Gemini key |
| `ADMIN_EMAILS` | your email: you get the Admin page, where you give friends access |
| `ALLOWED_ORIGINS` | `["https://<your-site>.vercel.app"]` (for now `["https://example.com"]`; the real URL after step 3) |

3. Deploy. When it's live, `https://<service>.onrender.com/api/v1/health`
   shows `{"status":"ok","db":"ok",...}`.

## 2b. Railway (API, instead of Render; no card during the trial)

Hugging Face Docker Spaces now need a paid plan, so the no-card option is Railway
(30-day trial with $5 of credit; the service sleeps when idle to save it).

1. railway.com → log in with GitHub → **New project → Empty project**, add a
   service `studypilot-api`.
2. Service **Settings**: Dockerfile path `Dockerfile`, health check path
   `/api/v1/health` (timeout 300), **Serverless / App sleeping** on, region EU West.
3. **Variables**: the six from the Render table plus `APP_ENV=production`,
   `AUTH_MODE=supabase`, `STORAGE_PROVIDER=supabase`, `LLM_PROVIDER=gemini`,
   `EMBEDDING_PROVIDER=gemini`, `RELEVANCE_MIN_SIMILARITY=0.60`, `PORT=8080`.
   Optional: `AI_PRICES`, for the cost column of the Admin page's AI usage (see
   `backend/.env.example`); leave it out on Gemini's free tier.
4. **Networking → Generate domain** (port 8080).
5. Deploy from `backend/` with the Railway CLI: `railway up --service studypilot-api`.
   Use the `*.up.railway.app` URL wherever this guide says `<service>.onrender.com`.

The container first runs `python -m app.wake`, which wakes a hibernated free
Supabase project over HTTP and waits for the database before migrations.

## 3. Vercel (website)

1. **Add New → Project**, import this repository, **Root Directory: `web`**.
2. Environment variables:

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_URL` | `https://<service>.onrender.com` |
| `NEXT_PUBLIC_SUPABASE_URL` | `https://<ref>.supabase.co` |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | the publishable key |

3. Deploy and note the site's URL.

## 4. Connect them

1. Render → `ALLOWED_ORIGINS` = `["https://<your-site>.vercel.app"]` → save (it redeploys).
2. Supabase → **Authentication → URL Configuration**: **Site URL** =
   `https://<your-site>.vercel.app`; **Redirect URLs**: add
   `https://<your-site>.vercel.app/auth/callback`.
3. Supabase → **Authentication → Sign In / Providers**: turn **Allow new users
   to sign up** off once your account exists; set the minimum password length to 8.
4. Open the site → **First time here or forgot your password?** → open the
   emailed link **in the same browser** → choose a password. After that, sign
   in with email + password (no emails, so Supabase's email limit doesn't matter).

To add a friend: open **Admin** in your account menu (top right), enter their
email and press **Give access**. The site creates their account (no email is
sent) and shows a temporary password once: send it to them yourself, and ask
them to change it with **Change password**. The same page resets a forgotten
password or takes access away (their data is kept). Sign-ups stay closed.

## 5. Keep it awake (optional)

Render's free API sleeps after ~15 idle minutes; the next request then takes
up to a minute (the site shows "Still working…"). Supabase pauses a free
project after a week without activity. A free monitor such as cron-job.org or
UptimeRobot calling `https://<service>.onrender.com/api/v1/health` every 10
minutes prevents both. (A GitHub Actions schedule would use up a private
repository's free minutes.)

## Notes

- Supabase's built-in email sender allows only a few sign-in emails per hour.
  Sessions last weeks, so this rarely matters; for more, add your own SMTP in
  Supabase → Authentication → Emails.
- Changing `EMBEDDING_MODEL` re-embeds old files on the next start.
