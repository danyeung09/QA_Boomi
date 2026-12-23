# QA Boomi — User Guide

QA Boomi is a QA companion for teams running Dell Boomi AtomSphere
integrations. It does two things: **monitors** what Boomi actually executed,
and lets you **test** the APIs your Boomi processes publish, on a schedule,
with a history of pass/fail results over time.

This guide covers every page in the app and the workflows they support. For
installation, see [SETUP.md](SETUP.md).

## Signing in

On a shared server, the app asks for a password; get it from whoever runs the
server. You stay signed in until you close the browser tab or click **Sign
out**. When the app runs only on your own machine, there is usually no password.

## Navigation overview

| Page | Purpose |
|---|---|
| **Dashboard** | At-a-glance health: KPIs, a 14-day pass-rate trend, recent runs. |
| **Test Suites** | Create/manage suites of API test cases; run them on demand. |
| **Test Runs** | History of every run (manual or scheduled), with per-case drill-in and CSV export. |
| **Executions** | Boomi process execution records, pulled from AtomSphere. |
| **Schedules** | Cron-based recurring runs of a test suite. |
| **Environments** | Boomi AtomSphere account connections used by suites and execution sync. |

---

## Dashboard

The landing page. Four KPI tiles:

- **Runs Today** — count of test runs started since midnight UTC.
- **7-Day Pass Rate** — percentage of runs in the last 7 days with status
  `pass`. Colored green (≥90%), amber (70–89%), or red (<70%).
- **Failed Executions (24h)** — count of synced Boomi `ExecutionRecord`s that
  started in the last 24h and ended in an error, failure, or aborted status. Requires at least one
  **Executions → Sync Now** to have run — this tile reflects only what's
  been synced, not live Boomi state.
- **Active Schedules** — count of enabled schedules.

Below that, a line chart of pass rate over the last 14 days (one point per
day; days with no runs show 0%), and a table of the 8 most recent test runs
— click a run to open its detail page.

---

## Environments

An Environment is one Boomi AtomSphere connection: account ID, username,
token, and base URL. Test suites and execution sync both reference an
Environment.

**Adding one**: fill in the form and click **Add Environment**. The token
field is write-only — once saved, it's encrypted and the API never returns
it, and the Environments table never shows it (this is intentional, not a
bug).

**Editing**: the page has no edit form. To change an environment, delete it
and add it again, or use `PUT /environments/{id}` from the API docs at
`/docs` on the backend. Leave the token out to keep the saved one; changing
the base URL requires entering the token again.

**Test Connection**: sends a lightweight query to Boomi's AtomSphere API
using the stored credentials. A success confirms the account ID, username,
and token are all valid and the account is reachable. If it fails, the
message distinguishes a few common cases (missing fields, bad
credentials/401, wrong account ID/404, network error).

**Deleting** an environment (after a confirmation prompt) also detaches (does not delete) any test suites
that referenced it — their `environment_id` becomes unset. Its synced
execution records **are** deleted.

---

## Test Suites

A Test Suite is a named, ordered group of Test Cases — think a Postman
collection. Each Test Case is one HTTP request plus a list of assertions.

### Creating a suite

From **Test Suites**, fill in Name / Environment (optional) / Description
and click **Create Suite**. Click the row to open its detail page.

### Adding test cases

On a suite's detail page, use the **Add Test Case** form:

| Field | Notes |
|---|---|
| Name | Shown in run results. |
| Method | GET / POST / PUT / PATCH / DELETE. |
| URL | Full URL — typically a Boomi-published API endpoint, or the built-in `/mock/echo` for practice (see below). |
| Headers (JSON) | e.g. `{"Authorization": "Bearer ..."}`. Defaults to `{}`. |
| Body (JSON, optional) | Sent as the JSON request body for POST/PUT/PATCH. Leave blank for GET/DELETE. |
| Assertions (JSON array) | See reference below. |

#### Assertion types

Assertions are a JSON array; each entry is checked independently and **all**
must pass for the case to pass.

```json
[
  { "type": "status_code", "value": 200 },
  { "type": "json_path", "path": "data.items[0].status", "value": "ok" },
  { "type": "contains", "value": "some substring" },
  { "type": "max_response_ms", "value": 500 }
]
```

- **`status_code`** — exact HTTP status code match.
- **`json_path`** — resolves a dotted/bracket path against the JSON response
  body (e.g. `data.items[0].status` or `$.data.items[0].status`) and compares
  it to `value`. Fails if the path doesn't resolve (wrong shape, non-JSON
  response, index out of range) or the value differs.
- **`contains`** — checks the raw response body text contains the given
  substring. Useful for non-JSON responses or partial matches.
- **`max_response_ms`** — fails if the request took longer than `value`
  milliseconds. Useful as a lightweight performance regression check.

Headers and assertions are validated when a case is saved: invalid JSON, an
unknown assertion type, a missing `value`, or a non-numeric `status_code` /
`max_response_ms` value is rejected. A case that is misconfigured anyway, or
that has no assertions at all, is reported as `error` without sending the
request — check the run's error message. A suite with no test cases also
reports `error`, since nothing was verified.

### Editing and deleting

The page can add and delete test cases, but not edit them: to change a case,
delete it and add a new one, or use `PUT /test-suites/{id}/test-cases/{case_id}`
from the API docs at `/docs`. Suites can likewise only be renamed or deleted
through the API (`PUT` / `DELETE /test-suites/{id}`). Deleting a suite also deletes
its test cases, run history, and schedules.

A deleted case no longer runs, but its name and results stay in past runs. Its
saved headers and body are erased, since they may contain credentials.

### The built-in mock endpoint

For practicing assertions or building a suite before you have real Boomi
endpoints handy, the backend exposes:

- `GET /mock/echo?status=200&message=hello` — returns that status code and
  `{"message": "hello", "requested_status": 200}`.
- `POST /mock/echo` with any JSON body — echoes it back as
  `{"received": <body>, "message": "ok"}`.

This is what the seeded demo suite uses.

### Running a suite

Click **Run Now**. Each test case executes in order; results appear
immediately below with per-case pass/fail/error and response time. The
overall run status is the worst of its cases (`error` > `fail` > `pass`).
Click **View full run →** for the full detail page, or find it later under
**Test Runs**.

---

## Test Runs

A running history of suite executions, manual or scheduled; the page shows
the 100 most recent. Filter by status (pass/fail/error) using the dropdown. Click a row to open the run
detail page, which lists every case's status, response code, response time,
and error message, and offers an **Export CSV** button for sharing results
outside the app.

---

## Executions

This is the "monitoring" half of the app — independent of test suites. It
shows Boomi `ExecutionRecord`s (i.e., what Boomi itself ran), synced from a
real AtomSphere account.

1. Select an Environment from the dropdown (it must have valid credentials
   — see Environments above). The dropdown also filters the table; **All
   environments** shows every synced record, but you must pick one
   environment to sync.
2. Click **Sync Now**. This calls Boomi's `ExecutionRecord` query API for
   roughly the last 24 hours and upserts results locally.
3. The table shows process name, atom name, status, start time, and any
   error message for each synced execution, newest first. Click **Load
   more** to see older ones beyond the first 100.

Sync is on-demand, not automatic — click **Sync Now** whenever you want a
fresh pull. (Wiring this into a schedule is a natural extension; today
Schedules only trigger test suites, not execution sync.)

---

## Schedules

A Schedule runs one Test Suite on a recurring cron schedule, using standard
5-field crontab syntax (`minute hour day month day_of_week`):

| Expression | Meaning |
|---|---|
| `0 */6 * * *` | Every 6 hours, on the hour. |
| `0 9 * * 1-5` | 9:00 AM, Monday–Friday. |
| `*/15 * * * *` | Every 15 minutes. |

Days of the week follow standard cron numbering: `0` or `7` is Sunday, `1` is
Monday, through `6` for Saturday. Names (`mon`, `tue`, …) also work.

Schedules fire in the **backend server's** time zone. Times shown in the app
are converted to your browser's time zone, so the two can differ if the server
is elsewhere.

Create one from **Schedules**: pick a suite, enter the expression, and click
**Create Schedule**.
The table shows whether it's enabled, and its last/next run times. Toggle
**Enabled/Disabled** to pause a schedule without deleting it — a disabled
schedule keeps its configuration but won't fire. **Delete** removes the
schedule; runs it already made stay in **Test Runs**.

Scheduled runs show up in **Test Runs** with `trigger = schedule`, exactly
like manual runs, so trend charts and history include both without any
extra filtering.

**Note**: schedules are registered with the in-process scheduler on backend
startup. If you insert a schedule directly into the database (rather than
through the UI/API — e.g. via a script), it won't actually fire until the
backend restarts and reloads all schedules.

---

## Typical workflows

**Stand up regression coverage for a new Boomi API:**
1. Add an Environment pointing at the Boomi account that owns the API (or
   reuse an existing one).
2. Create a Test Suite, add cases covering the endpoints/status codes you
   care about.
3. Run it manually a few times to confirm the assertions are correct.
4. Add a Schedule so it runs unattended, then check back on **Test Runs**
   or the **Dashboard** trend for regressions.

**Investigate a Boomi process failure:**
1. Go to **Executions**, sync the relevant Environment.
2. Filter/scan for the failed process; read its error message.
3. If it corresponds to a published API you also test, check whether your
   Test Suite caught it — if not, that's a gap to add an assertion for.
