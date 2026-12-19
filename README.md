# JustForNow

A holiday handover desk for temporary AWS changes. A checkout engineer pauses a reporting job during a sale, then goes off shift. The next engineer can see why it was paused, who owns the decision, and whether anything else changed before approving a restart.

## Architecture

```mermaid
flowchart TD
  Schedule[EventBridge schedule] --> Watcher[Watcher Lambda]
  Watcher --> Checks[Reporting rule and CloudWatch alarm]
  Watcher --> Trail[CloudTrail evidence]
  Watcher --> DB[(DynamoDB journal)]
  Watcher -->|Optional notices| SNS[SNS] --> SQS[Private SQS inbox]
  UI[React dashboard] --> API[Local Python operator API]
  API <-->|Connected mode| DB
  API <-->|Demo mode| Demo[(SQLite)]
  API -->|Recheck before approved restore| Checks
  API -->|Local drafts| AI[Ollama · Gemma 3 4B]
  API -->|Offline fallback| ML[Word embeddings or keywords]
  API -->|Confirmed preview only| Slack[Slack webhook]
```

The watcher records changes without permission to restore them. The browser calls the local operator API. Enable permissions belong only to the connected operator. A due date prompts review and never authorizes a write.

## Run locally

Use Python 3.11+ and Node 22.12+ with npm. From the repository root run

```sh
(cd frontend && npm ci && npm run build)
python3 -m backend.server
```

Open http://127.0.0.1:8765 in the same machine's browser. The default mode needs no AWS credentials. SQLite stores changes across restarts. Reset demo replaces sample data only. Connected mode uses the deployed DynamoDB table instead.

## Local generative AI with Gemma 3 4B

Install [Ollama](https://ollama.com/download). Start the desktop app or run `ollama serve` in another terminal. After the frontend build, run these commands from the repository root in place of the plain server command.

```sh
ollama pull gemma3:4b
python3 -m backend.server --ollama --setup-slack
```

Open [the dashboard](http://127.0.0.1:8765). Slack setup is optional. The current model runs through the loopback endpoint at `127.0.0.1:11434`. No model weights or credentials ship with this project.

- **Shift summary → Summarize with Gemma 3 4B** selects evidence from the first eight open assessments. The server renders the selected facts from the original records and always includes the highest priority item. Compare it with the evidence in the unchanged queue.
- **Slack handover → Draft with Gemma 3 4B** suggests a review question using the reason, resource type, state values, status and assessment. The preview expires in five minutes. A separate click is required to send.
- **Fill from a note** parses common dates locally first. Gemma can suggest a date and a verbatim reason for other notes. Check the proposed time and reason before saving.

Only one generation runs at a time. Busy, invalid or unavailable responses fall back to local evidence selection or a request for clarification. Model output may be wrong. It cannot call tools, approve a restoration or send messages. The optional Bedrock provider is disabled in this mode.

To check the installed model separately, run `python3 -m scripts.check_gemma` with Ollama running. This uses temporary sample data, checks all three generated drafts and exits with an error if a fallback was used. No AWS or Slack connection is needed.

If Ollama reports that Metal cannot allocate a buffer in a restricted macOS session, stop the running Ollama instance and start it in CPU mode. This was the configuration used for the live draft checks.

```sh
LLAMA_ARG_DEVICE=none LLAMA_ARG_N_GPU_LAYERS=0 GGML_METAL_DEVICES=0 OLLAMA_NO_CLOUD=1 ollama serve
```

## On-device handovers

With neither generative provider configured, open **Shift summary → Highlight distinct evidence locally** or **Slack handover → Match review question locally**. On macOS with Swift and the English Natural Language word embedding available, the server combines cosine similarity of averaged word vectors with word overlap. It retrieves a question from a status-specific set and selects up to three distinct assessment excerpts from the top eight changes, keeping the highest priority first. The first run may take longer while Swift builds its module cache.

These are retrieval and extractive summarization features. They do not generate free-form text. If embeddings are unavailable, the source label switches to **Local keyword matching**. Drafting stays on the machine and leaves the underlying queue and approvals unchanged. Sending to Slack is a separate confirmed step.

## Two-minute walkthrough

1. Start with checkout-api. Compare peak demand with the original concurrency. Select orders-worker to see why it still needs more time.
2. Click **Simulate a paused job**. The new reporting job was disabled without a review date. Choose **Set review**, enter “Pause reports during the Christmas checkout rush” and accept tomorrow's review time.
3. Use **Hand over** to assign holiday cover. Leave a note to check the queue before restarting. Show the Handover and Activity views.
4. Click **Skip ahead 1 day**. Select the reporting job, inspect the original and current states and approve the simulated restore. Show the verified state in Activity.
5. Open payments-fleet. A later edit blocks a stale restore. Show why a calendar reminder alone would miss that risk.

The local clock, people, changes and metrics are fictional. Recommendations use explicit rules. For capacity examples the last six observations must be present and peak demand must be at most 80% of original capacity to suggest restoration. This demonstration threshold needs workload-specific validation. Scheduled jobs require a human dependency check. No action runs automatically at expiry.

## Review priorities and shift handover

Click **Critical**, **Overdue** or another count to filter the queue. Click it again to clear the filter. Open **Review priority** for the scoring rule. The score estimates review urgency, not the likelihood of an outage. A blocked change adds 60 points to the starting score of 20. A muted alarm or elevated demand adds 35 once. A missing or due deadline adds 25. The maximum is 100. Critical starts at 80, High at 55 and Medium at 45. Resolved changes score zero. Restored counts only operator-approved restorations.

**Shift summary** lists up to eight open changes by urgency, with owner, evidence headline and deadline. Copy the summary for the incoming shift. When Bedrock is configured you can request a separate AI paragraph based on resource types, priority, assessment titles and details. This can incur charges. The deterministic queue remains visible even if the model is unavailable.

**Activity** opens the selected resource. Expand **Incident timeline** to inspect individual events. Similar restorations use previously closed, operator-approved changes of the same service. A shared resource name outranks matching reason words. The dashboard shows up to three examples when available. Recommendations never change permissions.

## Verify the project

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
sam validate --lint --region ap-south-1
sam build
```

For the optional browser check, install Google Chrome and run these commands from the repository root after building the frontend. The test starts its own loopback server with a temporary SQLite database. It never uses the configured AWS account or Slack webhook.

```sh
npm install --prefix frontend --no-save --package-lock=false playwright-core
NODE_PATH="$PWD/frontend/node_modules" python -m scripts.check_ui
```

Integration tests run AWS SDK requests against Moto. CloudTrail, Ollama and Bedrock use test responses. The HTTP test runs a loopback server and checks session protection, stale approvals and the proposal workflow. No AWS account is needed for these tests.

## How the connected backend works

1. The SAM stack creates an hourly reporting Lambda and a separate watcher Lambda. A CloudWatch alarm tracks report errors. It has no external action targets. EventBridge invokes the watcher every five minutes, even with the operator console closed.
2. The watcher saves the enabled rule and its target as a baseline in DynamoDB. It detects a later pause, checks CloudTrail for the actor and event, and records a request for the owner to set a reason and review time.
3. The local operator API and the watcher share a versioned record. An extension replaces the old deadline. A handover changes who owns the next review. A due review creates an activity entry. Nothing is automatically restored.
4. Optional SNS publishing is disabled by default. Setting PublishNotices=true creates a private topic, an encrypted SQS inbox with one-day retention, and a subscription restricted to the stack topic. No email or chat subscription is created. The topic receives notices for the whole sandbox. A failed publish is retried on a later run. Consumers can deduplicate using the notice reference.
5. Only a separately enabled operator can restart the reporting rule. The watcher has no permission to enable it. The operator records the approval, checks the rule, target and CloudTrail again, then verifies the enabled state. An uncertain outcome blocks further attempts until the rule is verified enabled in AWS.

## Drafting review dates

Run `python -m backend.intent` and enter “until 10 AM tomorrow for the sale”. This exact phrasing works offline. Ambiguous dates require clarification. The API also accepts a session-protected POST to `/api/propose` containing only a note. It returns a draft based on the session clock. Confirming a review requires a separate action. In the dashboard, choose Set review or Extend and open Fill from a note. Try “In 30 minutes for checkout maintenance” or “Until 2 January 2027 at 10 AM IST for returns”. The date picker remains editable.

## Handover suggestions

The local operator API ranks other team members by previous verified restorations on the same resource, then overlap in reason words for the same AWS service. It uses current open assignments to break ties and when history is absent. A handover always requires a person to confirm. Assignments are workspace labels, not IAM access grants.

With explicit opt-in, `--bedrock-model MODEL_ID` can be used on the command or the connected server. This sends unrecognized notes to Amazon Bedrock and may incur charges. The model can only propose a time and a reason. Validate the proposal manually, particularly relative dates. No model is selected by default.

## Deploying the sandbox

Use an authenticated AWS CLI profile in a dedicated account. Review the account and region before deployment. AWS resources, packaging storage and logs can incur charges. Run the validation and build commands above first.

```sh
aws sts get-caller-identity --region ap-south-1
python scripts/inline.py
aws cloudformation deploy --template-file .aws-sam/inline.yaml --stack-name justfornow-sandbox --region ap-south-1 --capabilities CAPABILITY_IAM --parameter-overrides PublishNotices=false
python -m backend.server --aws-region ap-south-1 --port 8766
```

The inline packaging script bundles the small watcher into the template so this path needs no separate deployment bucket. Run it again after any backend edits.

Open http://127.0.0.1:8766 and confirm the enabled baseline loaded before pausing anything. The operator needs cloudformation:DescribeStacks, events:DescribeRule, events:ListTargetsByRule, cloudwatch:DescribeAlarms, cloudtrail:LookupEvents and DynamoDB GetItem and PutItem on the stack table. Saving review metadata works by default. Enabling the job requires an additional flag and permission.

For an authorized test, disable only the stack's justfornow-demo-reporting-job rule. Leave the watcher running. Check the activity log after a watcher run. Confirm the reason, schedule a review and verify the due entry appears after the next five-minute interval. CloudTrail evidence can arrive late. To test restoration, restart the connected server with `--allow-demo-enable` and grant events:EnableRule scoped to the RuleArn output. Review and approve in the console. Check EventBridge independently.

For an alarm test, use only justfornow-demo-report-errors. Disable its actions after establishing the enabled baseline. Alarm evaluation continues. Verify the new review and private inbox notice, record a reason and deadline and wait for the due notice. Restoration requires cloudwatch:EnableAlarmActions on the AlarmArn output and the operator flag. The watcher itself has no enable permissions. Check the final ActionsEnabled value and reporting rule independently.

When finished, preserve any needed review history before deleting the sandbox. Removing the stack deletes its DynamoDB table. Use `sam delete --stack-name justfornow-sandbox --region ap-south-1` and check for retained logs and packaging resources.

## Limits

The live integration covers the reporting rule and the sandbox CloudWatch alarm. Capacity examples use simulated demand. Slack delivery requires a server-side webhook and an explicit send. Live billing, production login and per-user authorization are outside this sandbox. The shared journal is limited to a single DynamoDB item and refuses writes near its size limit. The watcher cannot observe every transient change between scans. CloudTrail lookup is bounded and delayed. Rule checks and enable calls are separate, so concurrent edits are still possible. Use only an isolated sandbox.

## AI assistance

OpenAI Codex assisted with implementation, test development, troubleshooting and documentation.

## Slack handover and Bedrock review questions

Select an open change, expand **Slack handover** and choose **Draft locally**. The preview includes baseline, override, observed state, owner, IST deadline, assessment and suggested cover. Copy works without any cloud credentials. Try payments-fleet to show how a conflicting edit changes the handover.

To enable delivery, create a [Slack incoming webhook](https://api.slack.com/messaging/webhooks) for a private test channel. Run these commands from the repository root in zsh with the Python dependencies installed. Paste the webhook only at the hidden prompt.

```zsh
read -rs 'JFN_SLACK_WEBHOOK?Slack webhook: '
echo
JFN_SLACK_WEBHOOK="$JFN_SLACK_WEBHOOK" python3 -m backend.server --slack --port 8767
unset JFN_SLACK_WEBHOOK
```

Open http://127.0.0.1:8767. Review the preview before choosing **Send to Slack**. That button posts the visible content, including resource and team names and the reason, to the webhook's fixed channel. Drafts expire after five minutes, are single use and become invalid if the revision or review status changes. Check Slack before retrying a network error. Never commit a webhook.

To use Bedrock with simulated resources, append `--bedrock-region ap-south-1 --bedrock-model MODEL_ID` to the server command using a Converse-compatible model or inference profile available to your AWS credentials. For connected resources use the existing AWS mode instead. Bedrock calls may incur charges. **Draft with Bedrock** sends the resource type, state values, reason, review status and assessment to generate one question. Remove confidential information from reasons first. The existing date helper may also send unmatched notes. The model cannot set the decision, change ownership, post to Slack or restore resources. A failed question request falls back to labelled local rules.

### Local Slack setup without a shell secret

Start `python -m backend.server --setup-slack` and open **Connect Slack** above the queue. Enter the incoming webhook in the masked field on your own machine. The server checks the URL format and stores it in process memory. No message is sent during setup. Confirm the intended destination in Slack before clicking Send. A restart drops the webhook. Use this only on a trusted single-user machine because other local processes may access the loopback server. Leave the flag off to disable setup.
