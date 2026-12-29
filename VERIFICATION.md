# Audience Monitor 0.2.9 verification

86 Python regressions and JS parser PASS. Exact interval validation/persistence across service restart for all seven options. Scheduled Twitch/YouTube mocked API requests at 1800, 3600, 7200 seconds with no extra check before due; interval increases do not cause immediate API requests, quota/retry/manual debounce preserved, Boosty watch not woken. Real local Chromium selected all new options, server persisted, manual refresh called, compact badge survives reload, RU/EN exact labels and 220/320/420 layouts no overflow or JS errors. No real accounts or production configuration used. Prior automatic port recovery and four-action installer preserved.

# Audience Monitor 0.2.8 verification

82 Python regressions PASS and JS parser PASS. Real local occupied port 18765 triggers bounded fallback and saves actual port, restart reuses it, singleton lock prevents duplicate instance. Actual same-service switch opens new listener and preserves old port when disk write fails or sign-in pending; exact saved URL, owned UUID/known-port migration, no automatic recreation of absent owned dock. Actual Chromium compact/full Change port cancel emits no request; confirmed switch returns valid 18767, copyable URL and manual OBS instructions; new page navigates and displays its port. RU/EN widths 220/320/420 checked; no overflow or JS errors. Tests use synthetic data, not user's account. Native Windows 0.2.8 not yet installed/tested, prior 0.2.6 installer window verified; no user DirectPipe or OBS modifications made during diagnosis. Start-menu Repair port and dock works independently of the dock; automatic owned migration only under closed-OBS validation.

# Audience Monitor 0.2.7 — port-conflict verification

Regression scenario: an unrelated local process occupies port 8765 and returns empty HTTP responses. The replacement default ports are 18765 and 18766. No unrelated process was stopped, no production OBS configuration changed during diagnosis. New launcher probes own branded product/version/demo identity directly, without proxies or redirects, distinguishes unknown/empty responses and returns an actionable conflict without launching or killing another process. No silent port fallback. Actual isolated service on default 18765 returned HTTP 200 root and health version 0.2.7; own launcher recognized it and stopped only synthetic fixture. 78 backend tests and JS parser PASS, including 7 added tests for port conflict and exact owned dock migration. Migration changes only owned unchanged old URL, retaining UUID/other fields and INI bytes outside target key, backup and no unowned changes. New version not yet installed on user PC. Previous four-action installer preserved and recommended background start checked on Finish.

# Audience Monitor 0.2.6 verification

First custom NSIS page now has four explicit unconditional buttons with direct handlers. Fresh embedded helper runs independent dock add/remove and uninstaller dock removal, including after app removal. Dock fixtures validate byte-level preservation, idempotency, portable, conflict, running OBS, backup, ownership and recovery. Windows native UI unavailable in cloud; NSIS compilation and packaged control wiring tested, not a simulator screenshot.

# Audience Monitor OBS 0.2.5 — verification (R2)

- R2: direct compact-card download opens exact bound-channel confirmation; cancel sends nothing and approval opens only the confirmed URL (mock system browser). Separate statistics and reports/settings buttons, truthful report-only/no auto-download note; actual browser regression repeated.

- 71 Python regression tests and JS parser PASS. Dedicated unsubscribe-report tests cover exact supplied header, empty reports without history erasure, date precision, exact reported reasons, same-name separate events, salted HMAC with raw email absent from saved DB/export, duplicate overlapping reports, channel isolation, invalid slug rejection, fixed official URL with explicit confirmation, stable file detection and restart deduplication. No external login/download during testing. Nonempty test rows were entirely synthetic.
- Actual Chromium on isolated local service with synthetic data and mocked system browser: cancel opens nothing, confirmation requests exact official channel path, watched new stat-unsubscribe_reasons (1).csv accepted and older files ignored, same-name events/date timezone displayed, no email in UI, header-only latest zero retains history, compact one/two-card selection, bound statistics link, switch pauses watcher and isolates history, 36 RU/EN theme/font/width layouts at 140% (220/320/420), no horizontal overflow/JS errors. Actual Windows native folder picker, NSIS execution, OBS CEF and live account are unverified.
- Installer autoDock and single-button removal retained from previous exact release. No standalone portable deliverable.

## Prior 0.2.4 and earlier
# Audience Monitor OBS 0.2.4 – verification

- Compact view preferences separate from acquisition enable flags. Older/malformed prefs safely load full-mode with all three selected, explicit empty selection is allowed with recovery. Settings persist to JSON and survive service restart without changing provider generations or wake events. 65 deterministic backend regressions PASS (63 prior +2 compact persistence/migration tests); CSV parser regression PASS.
- Actual Chromium on isolated real demo and blank local services (no workers/external account): compact default/full, selection and zero-card fallback, reload, Boosty details with compact-return shortcut, independent actual toggle, 280 layout checks (RU/EN × 5 themes × 7 fonts × widths 220/320/420/900 at 140% text), no horizontal overflow/JS errors. Actual demo shots marked synthetic. 0.2.3 installer automatic dock and remove behavior retained. No separate portable deliverable, internal ZIP solely build/parity input.
- Windows-native execution and real provider account authorizations are not independently verified. Boosty current production CSV format remains unverified.

## Prior 0.2.3 and earlier verification
# Audience Monitor OBS 0.2.3 – verification

- Official Boosty author announcements (2019): statistics page includes explicit subscriber dates and levels; subscribers table CSV export may be filtered. Current CSV format is unverified. Sources https://boosty.to/boosty/posts/b3ee22ed-07ff-4dbc-9eac-5778b80ee593 and https://boosty.to/boosty/posts/790103a8-b6fa-437f-9a65-42f33449c4cc . No private API, credential/cookie capture, scraping or automatic Boosty polling. Old VK OAuth and active polling disabled, history/settings retained.
- 63 Python tests PASS (55 regression/8 new Boosty): duplicate normalized reports, no absence-inferred event, explicit reported date including timezone, empty identity anonymous handling, stable ID evidence, private field and row-limit rejection, source isolation, persistence, legacy migration and HTTP fixed browser route/CSV. Pure JS CSV parser tests PASS (explicit mapping, quote/tab/semicolon, date and sensitive field rejection). Actual Chromium against isolated live local service: selected CSV with synthetic rows, explicit map values and dates, private header disabled, only normalized fields sent, status/paid-free distinction, duplicate import and absent row not falsely marked expired, four viewport widths, no JS errors. No real account/CSV used, sample CSV deliberately synthetic. Prior 0.2.2 installer/automatic OBS dock/removal settings preserved.
- User may provide anonymized report headers and synthetic sample rows to validate actual present-day schema. Windows native install and live account authentication remain untested.

## Prior 0.2.2 and earlier verification
# Audience Monitor OBS 0.2.2 – verification

## Guided local account setup

- One-time official provider app registration is required. No embedded/shared ID, intermediary API, password, cookie, scraping or unofficial token provider. Source uses fixed official registration URLs, validated OAuth URLs, local CSRF protection. Google Desktop JSON is parsed locally and saved directly to DPAPI-backed service storage without echoing secret to the DOM or localStorage. Existing explicit sign-out deletion semantics remain.
- 55/55 Python tests pass (26 previous Twitch/VK +17 YouTube +11 OBS config +1 fixed registration URL/CSRF/demo test). No external account or API login used.
- Actual Chromium headless onboarding regression `tests/ui-onboarding.js`: first-run choice, explicit official registration/browser calls, saved resume without repeat settings write, independent platform choices, VK callback, local Google Desktop JSON import and invalid rejection, closed advanced credentials, no secret echo/storage/external browser request, four widths. Existing browser regression 540 typography and other interaction checks pass. Screenshots are actual rendered local UI with blank/fixture account state, not real provider credentials.
- Prior 0.2.1 installer, automatic dock/ownership/backup, removal and service startup remain unchanged except version/resources. Real Windows install and account authorization untested.

## Previous 0.2.1 verification

## 0.2.1 auto-dock and installer

- Official OBS 33.0.3 `frontend/widgets/OBSBasic_Browser.cpp` reads and writes `[BasicWindow] ExtraBrowserDocks` with `title,url,uuid` in `GetUserConfig()`, `frontend/OBSApp.cpp` opens `obs-studio/user.ini`, reads `LastVersion` in `global.ini`; libobs `util/config-file.c` doubles backslashes and escapes CR/LF when saving. The editor follows these semantics and refuses unsupported format/version.
- 11 deterministic fixture tests: preservation of all other INI lines, original BOM/CRLF/LF, OBS escape/unescape and existing dock data, missing key insertion, idempotency, exact URL preservation, title conflict, malformed/duplicate config, old-version/process rejection, stale ownership and edited panel, removal blocked while open, concurrent file change and recovery, symlink/hardlink refusal, alternate portable path conflict. Tests use synthetic local files only.
- Windows-only code uses read-only Toolhelp process inspection, `GetFileSecurityW` to preserve DACL on temporary content, `ReplaceFileW` for atomic replacement and original backup, same-folder SHA checks. Race with unrelated process independently renaming files cannot be ruled out; no automatic overwrite/rollback on uncertain state. Windows execution not independently tested.
- Setup has an explicit independent checkbox for adding dock and background startup, plus Remove button that generates its own compiled uninstaller rather than executing an arbitrary existing command.

## Previous release baseline


- Runtime: official Windows x64 CPython 3.14.11 embedded ZIP from `https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip`; SHA-256 exactly matches the official release page `https://www.python.org/downloads/release/python-31411/`: `52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964`. The PSF runtime license remains included under `runtime/LICENSE.txt`. Only `python314._pth` is adjusted to include the adjacent application directory. No other binaries are added or changed.
- `python3 test_monitor.py`: 26 passing deterministic regression tests: complete Twitch pagination across 101 users; wrong owner, missing scope, complete zero, inconsistent count, duplicate IDs, cursor loop, incomplete pages, network failure; exact follow timestamp and stable IDs; baseline, confirmed disappearance across restart, transient absence, rename and refollow; VK aggregate-only count/delta and invalid counts; per-channel isolation; no API call when disabled; manual refresh debounce, 429 backoff, in-flight disable; token absence from JSON and read responses, device OAuth pending/refresh rotation, VK random state/one-use/error/expiry and exact redirect; settings locale/theme persistence; loopback Host, Origin and CSRF protections, UTF-8 CSV and callback fragment clearing. No real accounts or credentials used.
- `tests/ui-smoke.js`: actual Chromium mocked HTTP interface: 2 languages × 5 themes, all three tabs across 220/280/320/420/900 px widths, independent platform toggles, search and event filters, both OAuth link flows/system-browser command, cleared token inputs and no localStorage credentials, escaped XSS, zero JS errors.
- `tests/ui-real.js`: real local `app.py --demo --port 8766` service, separate temporary data, genuine SQLite history, actual CSS and CSP, expected confirmation timestamps, real settings persistence after reload and both locales/themes; no console errors.
- Actual local launcher test: Start Demo → health and full confirmed follower CSV → Stop Demo → restart same isolated demo history → state remains connected and counts unchanged → Stop Demo; PASS after fixing the Linux TCP listener restart behavior. Windows socket uses exclusive binding to protect its callback; Windows launch/restart remain untested.
- Manual visual review of actual rendered demo: compact 420px panel with full event timestamps, clear synthetic data marker, platform status and toggles. The recorded screenshots are from synthetic demo/fixture data, not a real user's channel.
- Windows-native execution and actual OBS CEF load have not been tested; this distribution is a portable local server and standard OBS Custom Browser Dock, not a compiled DLL. Windows DPAPI code and launcher are implemented, but actual Windows API execution is unverified. No live Twitch/VK tokens, real API authorization or production OBS/scenes touched.

## Rebuild

Download the official embedded runtime ZIP indicated above (checksum must match), then from the source directory run `python package.py --runtime path/to/python-3.14.11-embed-amd64.zip --out path/to/output`. The app uses only standard-library Python. The UI tests also require Node and a Chromium debugging environment; see their source for exact invocation. Windows launch scripts use the bundled interpreter, not a system Python installation.

## 0.2.0 extension: YouTube and typography

The 0.1.0 release archives remain unchanged. The new isolated version maintains the same data directory, credentials format and OBS URL with an additive SQLite table/config migration. Old Twitch/VK regressions still pass (26/26).

`python3 test_youtube.py`: 17/17 additional tests pass. Public subscriber pagination and exact official follow timestamp; 1,000 cap; hidden count unavailable; official period aggregate distinct from daily-row sum; missing report days remain missing; duplicate/incomplete/provider quota responses do not replace cache; no YouTube unfollow identity events after disappearance; independent disable stops requests and clears cache; ≥900s cadence and quota wait; old settings and SQLite migration; font family/scale validation and persistence; PKCE SHA-256 S256 and exact callback, single-use state, stale OAuth attempts ignored, exchange and scope/credential handling, account/secret changes purge prior data; refresh and revoked token cleanup; Google programmatic revocation and immediate local deletion even when revocation fails; 30-day expiry on startup/view; callback redirect strips authorization code, CSV formula protection and privacy page. All Google API responses/credentials synthetic. No real Google account, OAuth access or Windows OBS was tested.

### 0.2.0 UI regression

Actual Chromium mock matrix: 540 full layouts (three font families × 85/140% × five themes × two languages × widths 220/320/900 px × three tabs), no horizontal clipping after correction; separate Twitch/VK/YouTube platform switches, Google OAuth flow, public roster, missing dates distinct from returned zeros, safe ID/secret input, serialized font setting writes and `by SHADNI` footer. Actual separate demo app on 8767: YouTube report and current public names, Twitch/VK timeline, persisted font family/140% size, theme/language after HTTP/reload, no console errors. Authentic synthetic screenshots included separately.

### Windows installer

Compiled using official Debian NSIS 3.11-1 Win64 Unicode target. The original custom ICO, welcome image and header are included in source, and the installer version resources identify SHADNI. `RequestExecutionLevel user` manifest was independently inspected (`asInvoker`); PE32+ x86-64 GUI. Both Russian/English MUI languages, fixed per-user installation directory, HKCU uninstall entry, desktop/start shortcuts, explicit unchecked full removal checkbox; only known app files and app-specific settings/cache paths are deleted, no recursive deletion of other data. Google revoke helper executes only when the user explicitly chooses complete removal. Windows execution and real installation/uninstallation have not been tested; binary compiled and archive inspected without execution. Installer is not Authenticode-signed. No changes were made to the user's computer/OBS.

