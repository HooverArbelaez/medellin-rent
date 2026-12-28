# Medellín rent report

Public GitHub Actions project. Listing history is public. Keep personal information in Actions secrets. The report tracks monthly apartment asking rents in COP across Medellín. It does not measure signed leases or cover every property in the city.

## Set up and test

1. Use the main branch. Only give write access to people you trust with your workflow and its secrets.
2. For Gmail OAuth, enable the Gmail API, configure External consent with only gmail.send, then create a Desktop app client. Keep its JSON in Downloads outside the repository. Use production status before authorizing for long-term use. External testing refresh tokens for this scope normally expire after seven days.
3. In [Actions secrets](https://github.com/HooverArbelaez/medellin-rent/settings/secrets/actions), add GMAIL_USER for the sender and REPORT_TO for the recipient. To generate GMAIL_OAUTH_JSON, download this repository to your computer, extract it, and run the commands below in a terminal in the extracted folder with Python installed. Select the desktop client JSON and sign into the sending account. Approve only the send permission. The helper offers to copy the credential. Paste it directly into the Actions secret, then dismiss the helper. Do not share screenshots, enable clipboard syncing, or commit credentials. If clipboard history is on, clear it afterwards. OAuth takes precedence over the optional GMAIL_APP_PASSWORD fallback.

   ```powershell
   py -m pip install google-auth-oauthlib
   py authorize_gmail.py
   ```

4. Open [Actions](https://github.com/HooverArbelaez/medellin-rent/actions), then **Medellin rents**. Installing or editing the workflow runs a probe with no mail or history changes. Select a run and expand the report step to see each agency's count. You can repeat this through **Run workflow → main → probe → Run workflow**.
5. For a real delivery choose **Run workflow → main → manual → Run workflow**. Open the destination mailbox, check the subject and attached CSV, and check Spam if needed. Repeat manual mode to check changes. Each manual run sends one email. A maintainer can also trigger delivery with a main branch commit changing manual-run.txt with the exact message `Manual rent report`. The first successful collection per source establishes its baseline.
6. To explicitly enable daily runs after a pause, go to [Actions variables](https://github.com/HooverArbelaez/medellin-rent/settings/variables/actions) → **New repository variable**. Create **DAILY_ENABLED** with value **true**. Daily reports are enabled by default. Cron is 0 12 * * * (07:00 America/Bogota). GitHub can delay or skip scheduled starts under heavy load. No end date is configured. Check Actions after prolonged inactivity because GitHub can disable scheduled workflows in an inactive public repository.
7. To pause daily mail change **DAILY_ENABLED** to **false**. Manual runs remain available. To stop all jobs, open the workflow menu and choose **Disable workflow**. Revoke the app password in Google if retiring the project.

## Edit settings

Open [config.json](https://github.com/HooverArbelaez/medellin-rent/edit/main/config.json), click the pencil if necessary, edit values and choose **Commit changes**. Keep the quotes, brackets and commas. Preview with a probe after editing.

- sender and recipients hold only the names of the Actions secrets. Edit REPORT_TO in Secrets to change addresses. Separate multiple addresses with commas. Never commit an actual email address.
- groups are inclusive minimum and maximum m². A starts at 90 and B includes 50 through 60. null means no bound. Use non-overlapping ranges.
- neighborhoods is an empty list for all Medellín or a list such as ["Laureles", "Calasanz"]. rent_range has two optional COP bounds. There is no default price filter.
- review limits flag unusual area, rent or COP per m² for review. These are adjustable screening heuristics. Flagged rows remain in the CSV.
- Leave home blank in source control. Copy its JSON object, fill all fields and store it as the optional HOME_PROFILE repository secret to enable estimates. Use numbers for area, bedrooms, bathrooms, parking, estrato and admin in COP. Use a quoted neighborhood and "furnished" or "unfurnished". Up to ten same-neighborhood and furnishing peers within 25% of area are ranked by size, rooms, parking, estrato and administration. Their rent per m² quartiles times your area give low, middle and high estimates. No estimate appears without matches.

## Coverage and history

[Construcasas](https://www.construcasas.com.co/sitemap.xml) provides a sitemap and individual rental pages. [Santillana](https://inmobiliariasantillana.co/arriendo/apartamentos/) provides a paginated catalog and individual location checks. Both are conventional rental inventories. Explicit short stays are excluded. Contract duration is not always stated. Zone labels can differ between agencies. Missing attributes remain empty in CSV. An unknown fee inclusion leaves total blank. The report separates unknown furnishing from both known groups. No owner or agent fields are collected.

The additional catalogs are Integridad, Bienes y Asociados, Casa Baluarte, Futurama, 652 GI, Hábitat Grupo, Jiménez Asociados, La 99, Los Dukes, Metrópolis, Nuevo Milenio, Oportunidad Inmobiliaria, Ramírez H, Rogelio Acosta, Trianon and Tu Vivienda. The scraper checks sitemaps and verifies the city on each listing. Six agencies can run in parallel with one request at a time per host. A standard session cookie can be accepted on a same-URL redirect. Tu Vivienda can list a property that now redirects to its catalog home. We do not follow the redirect. A single such link counts as one missing observation, and a cluster of redirects freezes the source. Other redirects stop the source. Captamos is omitted because its sitemap returned HTTP 500.

## Portal coverage and restrictions

Each run reads one public, city-wide apartment rental results page per portal. Fincaraíz supplies listing fields in the public page data, Ciencuadras uses structured listing data and visible cards, and Metrocuadrado embeds the initial results in its HTML. No login, contact lookup, CAPTCHA handling, proxy, hidden service calls or blocked path is used. This is a ranked sample, not the full market. Contract duration and extras may be missing.

Fincaraíz and Ciencuadras prohibit automated extraction in their terms. Metrocuadrado restricts some paths and authorization has not been confirmed. These sources were added at the owner's direction despite these restrictions. Public availability does not grant permission. Collection could trigger access restrictions. Remove the portal names from the sources list in run.py to disable them. Review terms before continuing. To avoid publication of personal details only standardized titles, housing fields and listing links are retained.

A missing portal observation is excluded from the current sample but retained for future comparisons. It never triggers a confirmed removal based on rankings. Agency catalogs use the three-run rule. Entries over 500 m² are retained but flagged and excluded from statistics.

## Portal alerts

Ciencuadras describes saved-search email notifications. Fincaraíz and Metrocuadrado describe alerts, but email availability needs confirmation. An alert is a lead, not a complete inventory snapshot. Do not advance missing-listing counts based on email silence. The workflow does not read a mailbox. Do not commit email content to the repository.

Before enabling a source check its terms and robots.txt. At review on 2026-12-26 no separate scraping terms surfaced on Construcasas or Santillana. Review the sites periodically. The client rechecks robots, respects crawl delays, spaces requests by at least three seconds per host, caches responses within each run and retries transient failures. Blocks, redirects and challenges stop that source. Fincaraíz and Ciencuadras prohibit automated extraction. Metrocuadrado restricts relevant paths and permission was unverified. A licensed feed would improve coverage and access certainty.

history.json is generated and committed publicly by delivery runs. Keep it when editing settings. It holds first and last observations, price history, daily medians and the latest scheduled reservation. A missing source, incomplete page, zero matches or a fall exceeding 50% against the previous seven accepted counts freezes its history. Inspect alerts before treating inventory changes as market moves. Three successful absences retire a record. History includes inactive listings. Changing filters can affect the counts and may require a new baseline.

IDs are scoped to agency. Exact shared references or URLs are duplicates. Cross-site matches with the same neighborhood, area, rent, bedrooms and baths are possible duplicates. Review these manually. CSV retains flagged rows and the miss count. Statistics omit later duplicates, stale rows and outliers. Percentiles use linear interpolation. Best value compares each listing with its neighborhood, size and furnishing median, including itself, with at least one peer. Small samples are marked. Trends compare medians on dates exactly 7 and 30 days apart with matching source coverage. Manual runs also update history.

## Troubleshooting

- A red probe means at least one source failed. Check the source counts in Actions. A delivery run still emails after source errors, even if all fail. A runner outage, invalid configuration, failed push or Gmail failure can prevent delivery.
- If Actions cannot commit, check Settings → Actions → General → Workflow permissions and check branch protections. The job needs contents write.
- If authentication fails, check all three secret names and renew the OAuth credential or regenerate the app password if using SMTP. If Google does not offer app passwords, check its account restrictions. Check Sent before manually retrying. A daily reservation is committed before SMTP submission to prevent duplicate deliveries after uncertain errors. A failure after reservation may require a manual send. Never rerun an uncertain manual send without checking Sent.
- If a site blocks automation, leave it disabled and seek permission or a feed. For an ordinary cloud network problem where the agency allows access, move the workflow into a trusted private repository before using a self-hosted runner on your computer. Update the repository check in the workflow to match. Never expose a self-hosted runner to untrusted public workflows. A computer can also preview locally with Python 3.12 using the commands below. Preview writes report.html and active.csv without sending or changing history.

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python run.py preview
```
