# Website Intelligence AI 2.0 — Agency Foundation

This is the first agency-workspace foundation: dark Streamlit UI, Supabase email/password authentication, client records, multiple websites per client, and an agency dashboard.

## Important: preserve your existing analyzer

Keep a backup of your currently working `app.py` before changing your deployed repository. The foundation's Website Analyzer section is deliberately a placeholder: the legacy crawler/analysis/reporting functions must be moved into a module and wired to the selected client website in the next integration step. Do not delete the old app until that work is complete.

## 1. Create Supabase project

Create a project at https://supabase.com/. In Project Settings > API, copy:
- Project URL
- Publishable key (or legacy anon key)

Never use the `service_role` key in Streamlit or expose it in the browser.

## 2. Create database tables and security policies

Open Supabase Dashboard > SQL Editor, paste `database/schema.sql`, and run it.

The schema enables Row Level Security. Each agency user's records are scoped to `auth.uid()`.

## 3. Configure local secrets

Copy `.env.example` to `.env` and fill in your values. Do not commit `.env`.

## 4. Configure Streamlit Community Cloud

App > Settings > Secrets:

```toml
SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
SUPABASE_ANON_KEY = "YOUR_SUPABASE_PUBLISHABLE_OR_ANON_KEY"
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
GEMINI_MODEL = "gemini-3.5-flash-lite"
```

## 5. Install and run

```bash
python3 -m pip install -r requirements.txt
streamlit run app.py
```

## 6. Deploy

Commit the foundation files only after you have merged the legacy analyzer integration and tested locally:

```bash
git add app.py pages database modules requirements.txt .gitignore README.md .env.example
git commit -m "Add agency workspace foundation"
git push origin main
```

## Current scope

Included:
- Supabase email/password signup and login
- Agency dashboard metrics
- Client create/list/search
- Multiple websites per client
- RLS policies and profile trigger
- Dark theme

Not included yet:
- Legacy analyzer integration and audit persistence
- Team seats/invitations and agency roles
- Subscription billing, quotas and payments
- White-label report customization

Those are subsequent milestones. This is an initial foundation, not yet a complete production SaaS. Before public launch, add email verification/password recovery flows, rate limits, audit retention policies, monitoring, and tests.
