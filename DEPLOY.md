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
| `ALLOWED_EMAILS` | your email (comma-separated for more people) |
| `ALLOWED_ORIGINS` | `["https://<your-site>.vercel.app"]` (for now `["https://example.com"]`; the real URL after step 3) |

3. Deploy. When it's live, `https://<service>.onrender.com/api/v1/health`
   shows `{"status":"ok","db":"ok",...}`.

## 2b. Hugging Face Spaces (API, instead of Render; no card needed)

A Docker Space runs the same image. Catch: Spaces allow outbound connections
only on ports 80, 443 and 8080 by default, and Postgres needs 5432, so Hugging
Face staff must open 5432 for the Space (ask on discuss.huggingface.co).
Until then the Space fails at `alembic upgrade head` with a connection timeout.

1. huggingface.co → **New Space**: name `studypilot-api`, SDK **Docker**
   (Blank), hardware **CPU basic (free)**, visibility **Public** (the website
   must reach it; the Space's files are visible, but they hold no secrets).
2. Space → **Settings → Variables and secrets**: add the six values from the
   Render table as **Secrets**, plus these as **Variables**: `APP_ENV=production`,
   `AUTH_MODE=supabase`, `STORAGE_PROVIDER=supabase`, `LLM_PROVIDER=gemini`,
   `EMBEDDING_PROVIDER=gemini`, `RELEVANCE_MIN_SIMILARITY=0.60`.
3. huggingface.co → **Settings → Access Tokens**: create a **Write** token.
4. GitHub repo → **Settings → Secrets and variables → Actions**:
   secret `HF_TOKEN` = the token; variable `HF_SPACE` = `<hf-user>/studypilot-api`.
5. GitHub → **Actions → Deploy API to Hugging Face → Run workflow**. It copies
   `backend/` into the Space (and again on every push that changes `backend/`).
6. The API's URL is `https://<hf-user>-studypilot-api.hf.space`; check
   `/api/v1/health`. Use this URL wherever the guide says `<service>.onrender.com`.

A free Space sleeps after 48 hours without visits.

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
3. Open the site, sign in with an allowed email, open the link from the email
   **in the same browser**.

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
