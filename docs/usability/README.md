# Usability test: protocol and questionnaire

A small usability test of XAI Stability Studio with the System Usability Scale (SUS; Brooke, 1996), as planned in
the proposal (§17.2). It takes about 20 minutes per person. Aim for **at least 5 participants**; 8–12 gives a much
tighter estimate.

Scores are computed by `report/sus.py` and appear in the final report (Section 7.8) only when real responses exist.
**Never fill in or estimate answers on anyone's behalf.**

## Before you start

- Run the app (`docker compose up --build`, or `make api` plus `npm run dev` in `frontend`) on one laptop.
- Open <http://localhost:3000> on the Overview page, in a fresh browser profile so no earlier draft is stored.
- Have [`sample_patients.csv`](sample_patients.csv) ready on the desktop (synthetic data, no real people).
- Create the Google Form once (below) and open its fill-in link on a phone or a second tab. Printing this page
  works too.

## Remote sessions: share the app through one link

Participants who are not in the room can use the app in their own browser while you watch on a video call. Your
laptop runs everything; a free Cloudflare quick tunnel gives it a temporary public `https://…trycloudflare.com`
address. No Cloudflare account is needed. Run each command in its own PowerShell window, from the repository folder:

```powershell
make api
```

```powershell
cd frontend; npm run share:build; npm run share:start
```

```powershell
& "$env:LOCALAPPDATA\cloudflared\cloudflared.exe" tunnel --url http://localhost:3000
```

The last window prints the link (`https://some-random-words.trycloudflare.com`). Send it only to the participant, at
the start of the session.

- Keep the laptop on and awake for the whole session; the link stops working when the tunnel window is closed.
- The link changes every time you start the tunnel, so an old link cannot be reused.
- There is no login: anyone with the link can use the app while it is open. Close the tunnel window (Ctrl+C) after
  each session.
- `share:build` is only needed again after the code changes. `cloudflared.exe` was downloaded from Cloudflare's
  official GitHub release (version 2026.11.2, SHA-256 checked).

## Create the Google Form (once, about two minutes)

1. Open <https://script.google.com> with your Google account and click **New project**.
2. Delete the sample code, paste the whole of [`create_sus_form.gs`](create_sus_form.gs) and click **Save**.
3. Pick `createSusForm` in the function list and click **Run**. Google asks for permission the first time; allow it
   (the script only creates one form in your Drive).
4. Open **Execution log**. It prints an **EDIT** link (keep it to yourself) and a **FILL-IN** link (use it in the test).

The form has two pages. Page 1 is for you, the facilitator: participant code, date and the five tasks. Page 2 is for
the participant: the ten SUS statements and one comment box. It collects no names or e-mail addresses.

## Consent (read aloud, then ask for a yes)

> We are testing a website we built for our capstone project, not testing you. It takes about 20 minutes. You can
> stop at any time without giving a reason. We will not record your name, your screen or your voice; we only note
> whether each task was finished and your answers to ten statements, under a code like P03. The answers are used
> only in our project report. Do you agree to take part?

Record only the code, the date and the answers. Do not write names anywhere.

## Tasks

Give one task at a time. Do not help unless the participant is stuck for two minutes; then mark the task as not
completed and move on. Note `1` (completed without help) or `0` for each.

| # | Task (read this to the participant) | Completed when |
|---|---|---|
| t1 | "Which explanation method stayed most stable in the study? Find the answer." | They name the configuration shown first on the Research findings page (RQ2 tab) |
| t2 | "Upload the file `sample_patients.csv` and tell the app that `diabetic` is what should be predicted, with `yes` as the positive class." | The Datasets page shows the profile with the class balance |
| t3 | "Make the training data worse: remove 20% of the values, look at the result, and add it as a scenario." | A 20% missing scenario appears in the scenario list |
| t4 | "Choose only Logistic Regression and Random Forest, with one repeat, and start the run." | The run's page opens and shows progress |
| t5 | "When the run has finished, download the PDF report." | A PDF file is downloaded |

## Questionnaire (System Usability Scale)

After the tasks, ask the participant to rate each statement from **1 = strongly disagree** to **5 = strongly
agree**, giving their first reaction:

1. I think that I would like to use this system frequently.
2. I found the system unnecessarily complex.
3. I thought the system was easy to use.
4. I think that I would need the support of a technical person to be able to use this system.
5. I found the various functions in this system were well integrated.
6. I thought there was too much inconsistency in this system.
7. I would imagine that most people would learn to use this system very quickly.
8. I found the system very cumbersome to use.
9. I felt very confident using the system.
10. I needed to learn a lot of things before I could get going with this system.

Then ask: *"Is there anything you would change?"* and note the answer in a few words.

## Recording the results

**If you used the Google Form:** in the form, open **Responses → ⋮ → Download responses (.csv)**, then run:

```bash
uv run python report/import_form.py "path/to/the downloaded file.csv"
uv run python report/sus.py
make report
```

The importer checks every row (codes like P01, answers 1–5, no repeated codes) and refuses the file rather than
guessing if something is wrong.

**If you used paper:** copy `study/usability/responses_template.csv` to `study/usability/responses.csv` and add one
row per participant:

```
participant,date,t1,t2,t3,t4,t5,q1,q2,q3,q4,q5,q6,q7,q8,q9,q10,comment
P01,2026-11-25,1,1,1,1,1,4,2,4,1,4,2,5,1,4,2,"Wanted a hint on the lab page"
```

Then run:

```bash
uv run python report/sus.py   # validates the file, prints the scores, writes report/evidence/sus.json
make report                   # the report's Section 7.8 now shows the real results
```

## How SUS is scored

For each person, odd items score `answer − 1` and even items score `5 − answer`; the sum (0–40) is multiplied by
2.5, giving 0–100. The report gives the mean with a 95% confidence interval and places it on the curved grading
scale summarised by Lewis (2018), on which 68 is roughly average. With five people the interval is wide, so the
report treats the result as indicative.
