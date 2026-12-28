# La Cruz rent monitor

The code is public. Daily delivery is enabled by default. Only the scheduled reservation date is stored in plain text. If the encryption key is absent or incorrect, the job sends a snapshot and does not write any listing history. No real submission, password, mailbox or history is bundled.

## 1. GitHub and Gmail

Use only the existing HooverArbelaez/medellin-rent repository. This is a public repository. Only trusted maintainers should have write access. Never put personal details, raw responses, email addresses, keys or property settings in files, logs, issues or pull requests. Public workflows may be disabled after 60 days without repository activity. Check Actions after a long pause. The older citywide workflow is separate.

1. Existing send-only Gmail OAuth secrets are reused if no app password is supplied. To switch to SMTP, in the sending Gmail account enable [2-Step Verification](https://myaccount.google.com/signinoptions/two-step-verification), then create [an app password](https://myaccount.google.com/apppasswords) named La Cruz. If unavailable, check account restrictions. Never use your normal Google password.
2. In the repository open Settings → Secrets and variables → Actions → Secrets → New repository secret. Repeat for each row.

| Secret | Value |
| --- | --- |
| GMAIL_USER | Sending Gmail address |
| GMAIL_APP_PASSWORD | Optional when the existing Gmail OAuth client and refresh token work |
| REPORT_TO | Private destination address |
| CRUZ_HISTORY_KEY | Unique random password of at least 32 characters from a password manager. Keep a secure backup. Changing this breaks history access. |
| CRUZ_PROPERTIES | Optional private JSON object keyed P1, P2 and P3 with the same fields as config properties. Never edit personal details in public files. |

## 2. Preview, deliver and schedule

1. Select Actions → La Cruz rents → Run workflow → main → preview. The preview is emailed privately. An authorized maintainer can also edit la_cruz/trigger.txt on main with the exact commit message Preview La Cruz report. No public report artifact is uploaded. Check source status, the estimates and active.csv. Preview sends a message without saving history. Use probe for agency checks without mail. A maintainer can also send a manual run by changing la_cruz/trigger.txt on main with commit message exactly Manual La Cruz report.
2. To re-enable a paused schedule, select Settings → Secrets and variables → Actions → Variables → New repository variable. Set CRUZ_DAILY_ENABLED to true. The UTC cron is 30 12 * * * (07:30 Bogotá). GitHub may delay or miss starts. There is no end date. Monitor Actions minutes and failed-run notifications.
3. Run workflow → manual. Check your inbox and Spam for La Cruz rent report - YYYY-MM-DD and active.csv. A green run indicates Gmail acceptance only. Confirm receipt. Run preview again and check for zero duplicate changes. Manual deliveries are separate from the daily limit.
4. Set CRUZ_DAILY_ENABLED to false to pause. Manual runs still work. Disable the workflow from Actions to stop everything. Revoke both keys when retiring the service.

## Changes and methods

Edit CRUZ_PROPERTIES in repository secrets. Replace null with numbers for m2, bedrooms or current monthly COP rent. Edit groups in config.json areas to change geography. Leave La Cruz in group 1. Changing source filters affects comparisons. Edit REPORT_TO in Secrets to change recipient. Edit cron in the workflow to change time. Keep Bogotá dates. Run preview after edits.

Each agency has a separate adapter. Construcasas checks Medellín rental sitemap slugs. Santillana checks apartment cards and house or studio categories linked on the homepage. Both focus on local names and Manrique, then inspect listing details. Coverage can miss generic or mislabeled listings. No geocoder runs. Manually check uncertain locations. La Honda and Bello Oriente are retained as local sector labels as confirmed. The 11 areas exclude Santa Cruz and standalone Oriente. Bello Oriente and Manrique Oriental remain included. [City map](https://www.medellin.gov.co/servicios/metadatos_gis/CatalogoMapas/PDF/3-Manrique-P.pdf).

Ciencuadras and Fincaraíz are disabled due to published restrictions. Metrocuadrado has restricted paths and permission is unverified. No licensed feed was confirmed. Recheck terms before changing sources. The clients read robots, check policy links, cache within a run, wait at least four seconds per site and stop on access challenges. Check that page formats still match after errors. Direct collection from Facebook and WhatsApp is excluded. Facebook requires prior written permission for automated collection under https://www.facebook.com/robots.txt. No login, scraper or third-party collector is used.

Structured observations and fingerprints are encrypted before writing history.enc. The public file reveals timing and approximate data volume. The key is a random high-entropy secret. No preview artifacts are published. The report groups matching location, unit type, floor area, bedrooms, bathrooms and rent unless details conflict. Identical longer text also helps with sparse records. Grouping is approximate. Check flagged groups and short reposts. Price tracking uses stable IDs. Portal retirement takes three complete absences. Failed scans freeze that source. Estimates use active observations under 90 days old. Rows outside adjustable COP screening limits go to review. The limits are heuristics. Unknown furnishing is omitted from estimates. Utility inclusion is independent from separate metering. Combined kitchens without known premium finish are a proxy for basic units. Each estimate uses up to 30 closest peers, preferring La Cruz alone when it has three. The range shows quartiles and the median. Changes compare to the exact date seven days earlier. No feature premiums are assumed.

## Troubleshooting

- If Gmail fails, verify secret names and regenerate an app password. Check Sent before retrying. History and a daily reservation are committed before sending, so uncertain SMTP failures may require one manual recovery. Rerunning a scheduled job on the same Bogotá day skips delivery. Missing secrets, a failed history push or a runner outage can prevent mail.
- If the push fails, check Actions write permissions, branch protection and concurrent edits. Keep history.enc. Never force-push over another run.
- A source failure appears in the email. A zero after earlier results is flagged. Review the probe separately. For ordinary cloud networking failures on permitted sites, use a trusted private self-hosted Actions runner on your own always-on computer and change runs-on accordingly. Never use it to circumvent access restrictions. A permitted feed is another option.
- Local Python 3.12 checks from the la_cruz folder use python -m pip install -r requirements.txt then python -m unittest -v. Use python probe.py for robots only. python run.py preview writes preview.txt and active.csv. Keep production credentials in GitHub Secrets.

## Facebook search

The report includes manual links for La Cruz. For daily discovery of publicly indexed posts, add CRUZ_BRAVE_SEARCH_KEY under Settings → Secrets and variables → Actions → New repository secret. Review https://api-dashboard.search.brave.com/documentation/pricing before enabling. Remove the key to pause. Each delivery or preview makes 22 normal index searches, plus up to one retry per query on temporary failures. Probe mode does not use the key.

Ordinary public timeline and group posts can qualify without a category or listed price. Only neighborhood and rental search terms go to Brave. The job never signs in or requests Facebook pages. Coverage depends on indexing, with a one-month freshness filter. Unverified links appear only in the email, may repeat across days and never affect estimates. No raw search text enters history, logs or the CSV.
