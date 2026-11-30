# Starter Kit: Monitoring the "Ofek Rechev" Customer-Service Agent

The company, customers and data are fictional and were written for this exercise. This is the same company used in the Lesson 2 exercise.

## What's in This Folder

| File / Folder | Description |
|---|---|
| `agent/` | The agent: a model, five tools and a loop. `agent.py` is the core |
| `agent/llm.py` | Two "models": a simulated model (free, no key required) and the real Claude |
| `agent/tools.py` | The tools. The booking system and the ticketing system are simulated, with realistic waits and failures |
| `db/` | The conversations database (SQLite): `schema.sql` and `store.py` |
| `analytics/` | The pipeline: `extract.py`, `transform.py`, `load.py`, `report.py` |
| `simulate.py` | Runs simulated customer conversations through the agent |
| `chat.py` | Chat with the agent from the terminal |
| `pipeline.py` | Runs the pipeline and produces an HTML report |
| `seed_demo.py` | Two weeks of simulated history, for Langfuse and for the database |
| `trace_view.py` | Displays traces in the terminal, for working without Langfuse |
| `check_setup.py` | Checks that everything is installed and connected |
| `make_submission.py` | Checks that the submission is complete and builds the zip file for upload |
| `data/` | The company documents from the previous exercise |

## Installation

Requires Python 3.10 or later.

```
pip install -r requirements.txt
python check_setup.py
python simulate.py --n 3 --fast
```

## Langfuse Account (10 minutes, free)

Langfuse is a cloud service that receives the traces from your code and displays them. The free plan (Hobby) is sufficient for the entire exercise, and no credit card is required.

### 1. Sign Up

1. Go to https://cloud.langfuse.com.
2. Click **Sign up**. Signing up with **Google** is the simplest option. You can also use email and password, in which case you need to confirm the email you receive.
3. If you are asked about a **Region**, choose **EU**. If you have already signed up in the **US** region, that is fine too; just remember it for step 4.
   To tell which region you are in, check the address in the browser: `cloud.langfuse.com` is EU, and `us.cloud.langfuse.com` is US.

### 2. Organization and Project

1. The first screen asks you to create an **Organization**. Any name will do, for example your own name.
2. If a screen for inviting team members (**Invite members**) appears, skip it.
3. Create a **Project** named `ofek-agent`.

### 3. Keys

1. Inside the project: **Settings** (the gear icon in the side menu) → **API Keys** → **Create new API keys**.
2. A window opens with three values: **Secret Key** (starts with `sk-lf-`), **Public Key** (starts with `pk-lf-`) and **Host**.
3. **Copy all three now.** The Secret Key is shown only once. If you closed the window before copying it, create a new key pair. That is fine.

### 4. The `.env` File

1. In the exercise folder, copy `.env.example` to a new file named `.env` (exactly that: a dot followed by env, with no extension).
   The safest way is from the terminal, inside the exercise folder:
   - Windows: `copy .env.example .env`
   - Mac or Linux: `cp .env.example .env`
2. Open `.env` in an editor (VS Code or Notepad) and paste the values after the `=`, with no spaces and no quotes:
   ```
   LANGFUSE_PUBLIC_KEY=pk-lf-...
   LANGFUSE_SECRET_KEY=sk-lf-...
   LANGFUSE_BASE_URL=https://cloud.langfuse.com
   ```
   In the US region: `LANGFUSE_BASE_URL=https://us.cloud.langfuse.com`. You can simply copy the Host from the keys window.
3. Save the file.

### 5. Verify

```
python check_setup.py
```

A ✓ should appear next to `the keys work`. Then run:

```
python simulate.py --n 1 --fast
```

Wait half a minute, then open **Tracing** → **Traces** in Langfuse. If step 2a has been completed, a trace will appear. Before that, the list is empty, which is expected.

### Troubleshooting

| What you see | What to do |
|---|---|
| `no keys: offline mode` | The `.env` file was not found. Check that it is in the exercise folder (next to `check_setup.py`) and that it is named `.env` |
| On Windows, a `.env.txt` file was created | Notepad added an extension. Rename it from the terminal: `ren .env.txt .env` |
| ✗ next to `the keys work` | The keys were swapped, there is an extra space, or the region is wrong. Compare with the Host shown in the keys window |
| `could not reach Langfuse` | No internet connection, or the network is blocking it. You can continue in offline mode (see below) and connect later |
| The trace does not appear | Wait 30 seconds and refresh. Check that you are looking at the correct project (the selector at the top of the screen) |

The `.env` file stays only on your computer. Do not send it, commit it to git, take screenshots of it or submit it. Langfuse screenshots do not show keys, so those can be submitted.

## Langfuse Command-Line Tool (Optional)

Langfuse also has a CLI that reads and updates project data directly from the terminal, without opening the website. It requires Node.js.
It uses the same keys, and it can be pointed at the exercise's `.env` file. For example, the last five failed steps:

```
npx @langfuse/cli --env .env api observations list --level ERROR --limit 5
```

List of all commands: `npx @langfuse/cli api --help`; each command also has its own `--help`.
The tool is also designed for coding agents: you can ask Claude Code to explore your traces with it, for example: "Find the traces with the most errors and explain what happened in them."

## Sharing Traces for Review

Your Langfuse project is private, and the instructor has no access to it. To allow review, share two traces via a public link:

1. In Langfuse, open a trace that contains a tool call.
2. Click the **⋯** menu at the top of the trace and select **Make Public**. A message confirms that the trace is shared, and the link is copied.
3. Paste the link at the top of Part 1 in `REPORT.md`. To copy it again: the same menu → **Copy share link**.
4. Repeat with a trace that contains a tool error. Find one by filtering on **Level = ERROR**.

Anyone who receives such a link can see the full trace without signing in. Therefore, share only traces from the exercise. To stop sharing: the same menu → **Unshare**.

**Optional:** to let the instructor view your entire project, for example when you are stuck, invite them under **Settings** → **Members** with view-only permission (**Viewer**). The free plan allows two users per project, so there is room for you and the instructor.

**No account or no internet?** Everything also works without keys. Traces are written to `runs/spans.jsonl`, and `python trace_view.py` displays them as a tree.

## Where to Write Code

Each location is marked with `TODO`:

- `agent/agent.py`: three places: a trace for each turn, a generation for each model call, and a tool observation for each tool call (step 2)
- `db/store.py`: `save_turn` (step 3)
- `analytics/transform.py`: `percentile` and `find_loops` (step 4)

## The Model

The default is `LLM_BACKEND=sim`: a simulated model that chooses tools using simple rules. Its answers are simple, but its token counts, wait times and errors behave like those of a real agent. Costs are calculated using the `claude-sonnet-5-5` price list.

To work with the real Claude: set `LLM_BACKEND=anthropic` and `ANTHROPIC_API_KEY` in the `.env` file. The entire exercise costs about 30 cents.

## Settings for Step 5

At the top of `agent/tools.py` and `agent/agent.py` there is a block of settings: `SEARCH_FULL_DOCS`, `SEARCH_TOP_K`, `PARALLEL_SLOT_LOOKUP`, `MAX_STEPS`, `REPEAT_GUARD`, `PROMPT_CACHING`. Do not change them before step 5.

## Submission

**What to submit, so the work can be reviewed:**

| | What | Where |
|---|---|---|
| A | The code you wrote, with the settings changed in step 5 | `agent/agent.py`, `db/store.py`, `analytics/transform.py` |
| B | The report, with your name and answers in all four parts | `REPORT.md` |
| C | Two public trace links: one with a tool call and one with a tool error | At the top of Part 1 in `REPORT.md` (see "Sharing Traces for Review") |
| D | A screenshot of one session with more than one turn | In the `screenshots` folder |

**How to submit:**

```
python make_submission.py
```

The script checks that everything in the table is present and builds a single file, `lesson-03-submission.zip`, in the folder above the exercise folder.
It excludes the `.env` file with the keys and the `runs` folder, and it stops if it finds a key inside any other file.
Each line marked ✗ in its output describes what is missing. Fix it and run the script again; the file is updated.

Upload the file on the exercise page of the course website, under **Exercise Submission**. You can resubmit after making corrections.
Instead of the file, you can submit a link to a public GitHub repository with the same files. In that case, it is still a good idea to run `make_submission.py` first to check that nothing is missing.
