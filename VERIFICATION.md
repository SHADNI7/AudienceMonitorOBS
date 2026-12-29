# Audience Monitor 0.2.9 verification

86 Python regressions and JS parser PASS. Exact interval validation/persistence across service restart for all seven options. Scheduled Twitch/YouTube mocked API requests at 1800, 3600, 7200 seconds with no extra check before due; interval increases do not cause immediate API requests, quota/retry/manual debounce preserved, Boosty watch not woken. Real local Chromium selected all new options, server persisted, manual refresh called, compact badge survives reload, RU/EN exact labels and 220/320/420 layouts no overflow or JS errors. No real accounts or production configuration used. Automatic port recovery and four-action installer are included.

