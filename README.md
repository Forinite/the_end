# Remote PC Control — Stage 1 (communication foundation)

A Windows app (Python) and an Android app (Kotlin) that exchange **plain-text instructions over the internet via Supabase**.
**Stage 1 never executes anything.** The PC only receives, displays, acknowledges and logs instruction text.

```
Android ──insert row──▶ Supabase (Postgres + RLS) ──Realtime wake-up──▶ Windows
   ▲                                                                       │
   └──────────── status 'sent' → 'received' (acknowledgement) ◀────────────┘
```

## Layout
| Path | Contents |
|---|---|
| `supabase/schema.sql` | Tables, RLS policies, pairing RPCs, Realtime publication |
| `windows/` | Python + customtkinter desktop app (tray, dashboard, pairing tab) |
| `android/` | Kotlin + Jetpack Compose app, Gradle build |
| `.github/workflows/android-build.yml` | Builds the APK and uploads it as an artifact |

## 1. Supabase setup
1. Create a Supabase project.
2. **Authentication → Sign In / Providers → enable “Allow anonymous sign-ins.”** Each device gets its own anonymous identity; there are no user accounts.
3. Run `supabase/schema.sql` in the SQL editor.
4. Copy the **Project URL** and the **anon (public) key** from Project Settings → API. Never use the `service_role` key in either app.

## 2. Windows app (Python 3.11+, Windows 10/11)
```powershell
cd windows
python -m venv .venv ; .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # fill in SUPABASE_URL and SUPABASE_ANON_KEY
python main.py
```
- The X button hides the window to the system tray; “Open” in the tray menu restores it, “Quit” exits.
- The refresh token is stored in Windows Credential Manager (DPAPI-protected) via `keyring`. Logs: `%LOCALAPPDATA%\RemotePCControl\app.log` (no credentials are logged).

## 3. Android app
**Via GitHub Actions (no local tooling):**
1. Push this repo to GitHub (a *private* repo is recommended).
2. Settings → Secrets and variables → Actions → add `SUPABASE_URL` and `SUPABASE_ANON_KEY`.
3. Run the “Build Android APK” workflow (or push to `main`). Download **remote-pc-control-debug-apk** from the run’s Artifacts, unzip, and install the APK (allow installs from unknown sources).

**Locally:** install JDK 17 + Android SDK, copy `android/local.properties.example` to `android/local.properties`, fill it in, then run `gradle assembleDebug` inside `android/` (Gradle 8.10+; no wrapper jar is committed). Output: `android/app/build/outputs/apk/debug/`.

The anon key is *designed* to be embedded in clients; data is protected by RLS, not by hiding that key. The APK is debug-signed (installable). No signing keys or secrets are in the repo.

## 4. Pairing flow
1. Windows → **Pairing & Settings → Generate pairing code**. A random 10-digit code is shown (valid 10 min). Only its SHA-256 hash is sent to Supabase.
2. Android → **Settings** → enter the code → **Pair**. The server verifies it, binds the two device identities, and deletes the code (one-time).
3. Both apps keep their refresh tokens in secure storage (Keystore-encrypted prefs / Credential Manager), so restarts do not require pairing again.
4. **Revoke** (either side) disables all access immediately via RLS. **Regenerate credentials** (Windows) also discards the PC identity and issues a new code. Android’s revoke also discards the phone identity.
5. Brute-force defence: 5 failed attempts/hour per identity and 30/min globally, plus code expiry.

## 5. Protocol & delivery semantics
- A message = metadata columns (`id`, `sender_uid`, `sender_device_name`, `created_at`, `status`, `received_at`) + one plain-text `instruction` (1–2000 chars, enforced in the DB).
- The phone generates the message UUID, so a retry after a lost response is idempotent (duplicate key → treated as stored).
- States on the phone: **Sending → Sent (stored on server) → Acknowledged (PC marked it received) / Failed (Retry)**. “Acknowledged” appears only after the PC’s update lands.
- The PC acknowledges with a conditional `UPDATE … WHERE status='sent'`, so a message is surfaced at most once even across restarts or overlapping sync paths.
- Realtime events wake both apps; each then re-queries state, so a missed event cannot lose a message. A 20 s poll is only a safety net. Both apps reconnect with backoff and refresh on reconnect.
- **Limits:** not-yet-sent messages live in memory on the phone; if Android kills the app before a failed message is retried, it is lost (acknowledged/stored messages persist server-side). There is no “guaranteed delivery” claim: undelivered messages simply stay `sent` until the PC is online.
- The Windows app contains no `eval`/`exec`/`subprocess`/shell calls; text is only rendered in labels.

## 6. Test checklist (Stage 1 done when all pass)
- Pair; restart both apps; still paired. Revoke; the phone can no longer send/read.
- Send `screenshot`, `volume:50`, `display:info`, and arbitrary multi-line text: each appears **verbatim** in the PC’s history with timestamp, ID and “Acknowledged”; the phone shows “Acknowledged by PC.”
- Disable phone network → send → shows Failed/Retry; re-enable → Retry → delivered once. Disable PC network → messages stay “Sent”, then are picked up and acknowledged after reconnect.
- Confirm no screenshot is taken, volume doesn’t change, nothing is executed.
- Try reading the tables with another anonymous identity (should return no rows).

## 7. Verification status — please read
This code was written **without** being able to run either app or reach Supabase/Maven/PyPI in the authoring environment. Python files were syntax-checked only. Kotlin was not compiled and the SQL was not executed. Expect to fix small issues on first run, most likely in third-party API details (`supabase-py` realtime callbacks, `supabase-kt` 3.0.x imports/signatures, `security-crypto` alpha). Versions are pinned (`supabase-kt` BOM 3.0.3, Ktor 3.0.3, AGP 8.7.3, Kotlin 2.0.21) to make such fixes predictable.

## 8. Reserved for later stages
Screenshot flow: Windows captures → uploads to Supabase **Storage** → sends an image reference through `messages` → Android downloads it. Images must never travel through Realtime. Each capability in `windows/app/capabilities.py` has an `instruction_prefix` for future routing.
"# the_end" 
