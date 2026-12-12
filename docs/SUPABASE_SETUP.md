# Supabase development setup

Use a dedicated development project and fictional test accounts. Run migrations only against the authorized development database.

The RoleFit development project already has the localhost Site URL, both exact redirects, email and registration enabled, required email confirmation, an eight-character minimum, and the configured private `resumes` bucket. Alembic revision `0001_profiles` is applied and installs the storage read policy. The restricted `rolefit_runtime` login is configured. The operator and runtime connections both passed verification, and the online Alembic drift and backend readiness checks passed.

## Auth dashboard

1. Open **Authentication → Providers → Email**. Enable email/password sign-up and **Confirm email**, and set the minimum password length to at least eight characters.
2. Under **Authentication → URL Configuration**, set the Site URL to `http://localhost:3000`. Add these exact Redirect URLs:

   - `http://localhost:3000/auth/confirm`
   - `http://localhost:3000/reset-password`

3. In **Authentication → Email Templates**, set the action link in **Confirm signup** and **Reset password** to the following template. The application supplies the specific allowlisted destination for each flow through `RedirectTo`.

   ```html
   <a href="{{ .RedirectTo }}#token_hash={{ .TokenHash }}">Continue to RoleFit</a>
   ```

   Use distinct email subjects and text for verification and recovery. Preserve the fragment syntax. Supabase issues the one-time value and RoleFit submits it to a server action after an explicit user action. The fragment stays out of HTTP URL and referrer logs. Disable email click tracking if it modifies the link. This project's dashboard currently locks template editing with the default email service. Configure an authorized SMTP account under **Authentication → Emails → SMTP Settings**, or use an existing supported email delivery option that enables template editing. Then set the link in both templates and test delivery before running Auth acceptance.

4. Copy the project URL and its **Publishable key** from the dashboard. The backend delegates signature verification to that same project, including projects using legacy JWT signing. Use a publishable key for the API gateway.

See [Supabase Auth email templates](https://supabase.com/docs/guides/auth/auth-email-templates) and [redirect URL configuration](https://supabase.com/docs/guides/auth/redirect-urls).

### Brevo delivery for hosted acceptance

The hosted dashboard accepted the confirmation and recovery template edits. The initial signup attempts and both frontend retries failed with Brevo SMTP `535 5.7.8 Authentication failed` in Supabase Auth logs. Those attempts created neither hosted test account. Brevo subsequently accepted one direct authentication attempt with SMTP `235` on port `587` over STARTTLS (TLS 1.3), with certificate and hostname verification. The direct test sent no email. Before correction, the Supabase dashboard showed the correct relay host, port `465`, and a username that differed from the Brevo SMTP login. The stored password is hidden.

After the operator saved port `587` and the tested login and key, both authorized test accounts were created through the RoleFit frontend. Supabase recorded confirmation send timestamps, and Brevo showed `Delivered` for both confirmation messages. Email verification, password recovery, and the signed-in acceptance checks still require completion.

RoleFit reads `token_hash` from each email link's fragment and verifies it server-side through Supabase. The default Supabase links do not supply that fragment, and this project's dashboard requires an eligible delivery option to edit the templates. The built-in mailer also limits recipients to organization team members and currently allows two messages per hour across the project. Keep email confirmation enabled.

1. In Brevo, authenticate a sending domain and configure a verified sender. Under **Settings → SMTP & API → SMTP**, copy the SMTP login and create a dedicated SMTP key.
2. In Supabase, open **Authentication → Emails → SMTP Settings**. Enable custom SMTP, set host `smtp-relay.brevo.com` and port `587`, use the Brevo SMTP login for username and the SMTP key for password, and set the sender to the verified address with name `RoleFit`. Enter the key directly in Supabase.
3. In the two Supabase templates above, use the token-hash link and disable email click tracking with the delivery provider. Confirm the messages arrive in the authorized test inboxes before running the acceptance checklist.

See [Supabase SMTP limits and setup](https://supabase.com/docs/guides/auth/auth-smtp), [Brevo SMTP settings](https://help.brevo.com/hc/en-us/articles/7924908994450-Send-transactional-emails-using-Brevo-SMTP), and [Brevo SMTP keys](https://help.brevo.com/hc/en-us/articles/7959631848850-Create-and-manage-your-SMTP-keys).

## Environment files

Add the new fields to your existing ignored files without overwriting unrelated settings. In `frontend/.env.local`, set `NEXT_PUBLIC_SITE_URL=http://localhost:3000`, `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1`, `NEXT_PUBLIC_SUPABASE_URL`, and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`. In `backend/.env`, set matching `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY`. Keep `CORS_ALLOWED_ORIGINS` restricted to the frontend addresses you use.

Use `MIGRATION_DATABASE_URL` for an operator connection and `DATABASE_URL` for the restricted application login. Copy the project's direct connection string (if the network supports its address family) or the **Session pooler** string from **Connect**. Use `postgresql+psycopg://`, the indicated hostname, port and database, and `sslmode=require` or stronger hostname verification with the appropriate CA. URL-encode passwords before placing them in a URL. Keep both connection strings server-side. In deployed environments, supply the operator connection only to the migration process.

On Windows, open the ignored file from the repository root with `notepad backend\.env` and save the operator URL as `MIGRATION_DATABASE_URL`. Keep it out of terminal commands, logs, chat, and Git.

For the shared Session pooler, use the dashboard's exact host and project reference. The RoleFit development pooler host is `aws-0-ap-northeast-1.pooler.supabase.com`. Replace the password placeholder with the URL-encoded Supabase database password. A copied URI needs the Psycopg scheme shown here.

```dotenv
MIGRATION_DATABASE_URL=postgresql+psycopg://postgres.<project-ref>:<url-encoded-password>@<session-pooler-host>:5432/postgres?sslmode=require
```

Leave `DATABASE_URL` empty until the restricted role can log in. An invalid nonempty `DATABASE_URL` prevents the backend from loading its settings, even for public liveness or Alembic. The runtime pooler URI uses `rolefit_runtime.<project-ref>` and its own password.

The current development connection strings use `sslmode=verify-full` with the CA listed in the project's **Database → Settings → SSL Configuration**. The CA is stored locally at `backend/private/supabase-pooler-ca.crt`, and the two URLs point to it with `sslrootcert`. If moving the checkout, update those paths in the ignored environment file. See [Supabase SSL modes and CA setup](https://supabase.com/docs/guides/platform/ssl-enforcement).

Before running hosted checks, confirm the project reference in **Connect** matches the Auth project used by both apps. For the direct connection, the reference is in the database hostname. For the shared Session pooler, it is in the username suffix. Set `NEXT_PUBLIC_SITE_URL` explicitly for a production build and rebuild after changing public environment variables. Keep the contents of both environment files outside chat and Git. See [Supabase connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres).

## Migrations and runtime privileges

For an already migrated project, run the read-only checks from `backend/`.

```sh
uv sync --locked
uv run alembic heads
uv run alembic current
uv run alembic check
```

For a confirmed empty database with authorized SQL Editor access, Alembic's offline workflow can generate `uv run alembic upgrade base:head --sql` for execution as a single transaction. The script creates the same `public.alembic_version` table and records the same revision. This is how the RoleFit development project was migrated. Once its operator URL is available, run `uv run alembic current` and `uv run alembic check` to verify it online. See [Alembic offline SQL generation](https://alembic.sqlalchemy.org/en/latest/offline.html).

For a new environment, create the dedicated role with the first statement below, set its password through an interactive authorized `psql` session with `\password rolefit_runtime`, then enable login and apply the grants after the Alembic migration. The current RoleFit project already has the login and grants. The Session pooler username format is `rolefit_runtime.<project-ref>`; use the exact project ref shown under **Connect**.

```sql
CREATE ROLE rolefit_runtime NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS;
ALTER ROLE rolefit_runtime LOGIN;
GRANT CONNECT ON DATABASE postgres TO rolefit_runtime;
GRANT USAGE ON SCHEMA public TO rolefit_runtime;
GRANT SELECT ON public.profiles TO rolefit_runtime;
GRANT INSERT (id, full_name) ON public.profiles TO rolefit_runtime;
GRANT UPDATE (full_name, career_stage) ON public.profiles TO rolefit_runtime;
```

The runtime login must be separate from the migration/table owner and have no elevated memberships. It is subject to RLS. The runtime login's database access should target the project dedicated to RoleFit. Verify its grants after applying migrations and review any project-specific default grants.

For a future model change, run `uv run alembic revision --autogenerate -m "describe the change"`. Inspect the revision and offline SQL, add any required RLS policies or triggers explicitly, and test against a disposable database before applying. Review the downgrade for data loss before considering its use on an existing database. Alembic owns the RoleFit schema, with Supabase retaining its managed schemas.

For the opt-in local SQL test, initialize a fresh loopback-only PostgreSQL cluster and create an empty database named `rolefit_m2_test`. Set `ROLEFIT_TEST_POSTGRES_URL` to its operator connection and run `uv run pytest tests/test_postgres_integration.py`. The fixture creates test roles and stand-ins for the Supabase-managed schemas. Use a disposable cluster with trusted local connections for the synthetic runtime login. This test covers SQL behavior independently of hosted Supabase.

## Private storage

Under **Storage**, create a bucket named `resumes` with **Public bucket** off. Set it to allow PDF (`application/pdf`) and DOCX (`application/vnd.openxmlformats-officedocument.wordprocessingml.document`) with a 5 MB file size limit to match the existing UI. Keep the bucket private. The convention is `<verified-auth-user-uuid>/<resume-uuid>/original.<pdf-or-docx-extension>`. Migration `0001_profiles` creates an authenticated read policy limited to the user's first folder and Supabase-recorded owner. M2 grants no object write access. When M3 introduces upload and download, derive the prefix from verified context and use time-limited signed URLs for authorized access.

## Development acceptance check

1. Restart both apps and confirm `/api/v1/ready` returns `{"status":"ok"}` after the migration and runtime grants.
2. Register a fictional account and verify the inbox prompt, email confirmation, workspace access, and persistence across refresh. Sign out and confirm that a direct protected route redirects to login. Try an invalid password and a valid login from an intended workspace link.
3. Save a full name and career stage in Settings. Reload Settings and Dashboard to verify persistence. Repeat with a second account and verify that both accounts see only their own profile. With the second user's authenticated database identity, verify the first profile returns zero rows on a direct Supabase Data API read and update. Keep test credentials and tokens outside logs and command history.
4. Request a recovery link, reset the password, and verify a new login. Reuse a consumed link and test an expired link to verify the request-again flow. Check an unknown address receives the same visible recovery message.
5. In Storage, verify `resumes` is private and inspect its `rolefit_resume_read_own` policy. Confirm there are no broad project policies granting access or writes for this bucket. If testing a synthetic object, use a dedicated development owner fixture and confirm anonymous access and the other user's authenticated access fail. Use the Storage API or dashboard to manage fixtures.
