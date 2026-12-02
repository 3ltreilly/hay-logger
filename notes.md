handy info on plotting
https://forum.djangoproject.com/t/django-plotting/13076/5

## TODO: email alert for a forgotten log (UN008)

Use the Synology to send the email (no mail settings in Django). Start with `/req-feature`:
UN008 already covers it, so only SRS items are needed, likely in a new area (e.g. `MAIL`).

1. App: a management command, `python manage.py check_missing_logs`, that runs
   `missing_log_alerts()` (`log_app/missing_logs.py`). Nothing missing: print nothing,
   exit 0. Alert open: print the alert and `raise CommandError(...)` (exit 1). Maybe fail
   only on the first day over the limit and then weekly, so it doesn't email every day.
2. DSM: Control Panel > Notification > Email, set up once (check if it already is).
3. DSM: Control Panel > Task Scheduler > Create > Scheduled Task > User-defined script,
   user root, daily (e.g. 7 a.m.):
   `/usr/local/bin/docker exec hay-logger python manage.py check_missing_logs`
   Settings tab: tick "Send run details by email" and "Send run details only when the
   script terminates abnormally". Test with the Run button.
4. Note the Synology task in CLAUDE.md (Deployment), since it lives outside git.

Side effect: if the container is down, `docker exec` fails and DSM emails that too.
Later, Django's `send_mail()` could replace the failing exit for a nicer email.
