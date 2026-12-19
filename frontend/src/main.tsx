import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  AlarmClockCheck,
  ArrowRight,
  ArrowRightLeft,
  ArrowUpRight,
  CalendarClock,
  ChevronRight,
  CircleCheck,
  CirclePause,
  Clock3,
  Cloud,
  FastForward,
  History,
  Inbox,
  Layers,
  ListFilter,
  Monitor,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldAlert,
  Snowflake,
  UserRound,
  Users,
  X,
} from "lucide-react";
import "./style.css";

type Item = {
  id: string;
  name: string;
  kind: string;
  before: number | string;
  after: number | string;
  current: number | string;
  owner: string;
  reason: string;
  at: string;
  due: string | null;
  risk: string;
  score: number;
  restored_by_operator?: boolean;
  status: string;
  title: string;
  detail: string;
  samples: number[] | null;
  note?: string;
  evidence?: string;
  precedents?: {
    name: string;
    owner: string;
    same: boolean;
    shared: string[];
    at: string;
  }[];
  candidates?: { owner: string; open: number; basis: string }[];
};
type Data = {
  now: string;
  mode: string;
  items: Item[];
  team: string[];
  rev: number;
  token: string;
  writes: boolean;
  slack?: boolean;
  slackSetup?: boolean;
  model?: string;
  localAI?: boolean;
  history: { at: string; name: string; message: string; id: string }[];
};
const fmt = (s: string) =>
  new Date(s).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  });
const when = (x: Item, now: string) => {
  if (x.status === "Resolved") return "Closed";
  if (!x.due) return "No review set";
  const n = (Date.parse(x.due) - Date.parse(now)) / 3600000;
  return n === 0
    ? "Due now"
    : n < 0 && n > -1
      ? "Overdue <1h"
      : Math.abs(n) < 1
        ? "Due within the hour"
        : Math.round(Math.abs(n)) + "h " + (n < 0 ? "overdue" : "left");
};
const initials = (s: string) =>
  s
    .split(" ")
    .map((v) => v[0])
    .join("");
function Scene() {
  const trees = (
    start: number,
    count: number,
    y: number,
    height: number,
    fill: string,
  ) =>
    Array.from({ length: count }, (_, i) => {
      const h = height * (0.43 + Math.abs(Math.sin(i * 36 + height)) * 0.58),
        x = start + i * 19;
      return (
        <use
          key={i}
          href="#pine"
          transform={`translate(${x},${y + 15 * Math.sin(i / 4)}) scale(${h / 100})`}
          fill={fill}
        />
      );
    });
  return (
    <svg
      aria-hidden="true"
      className="scene"
      viewBox="0 0 810 200"
      preserveAspectRatio="xMaxYMax slice"
    >
      <defs>
        <linearGradient id="sky" x2="0.2" y2="1">
          <stop stopColor="#26416a" />
          <stop offset=".5" stopColor="#8996b4" />
          <stop offset=".8" stopColor="#ffc397" />
        </linearGradient>
        <linearGradient id="fade">
          <stop stopColor="#142540" />
          <stop offset=".52" stopColor="#142540" stopOpacity="0" />
        </linearGradient>
        <path
          id="pine"
          d="M-2 0v-11h-20l13-24h-8l12-23h-7L0-100l12 42H5l12 23H9l13 24H2V0Z"
        />
      </defs>
      <rect width="810" height="200" fill="url(#sky)" />
      <circle cx="583" cy="87" r="38" fill="#ffdbab" />
      <path
        fill="#627391"
        d="M0 200V95L200 30 315 88 404 49 420 62 449 38 540 112 641 75 703 27 810 92V200Z"
      />
      <path
        fill="#c5d1de"
        d="M355 71l49-22 16 13 29-24 67 55-49-24-14-18-17 22-1-9-31 19 7-17-6-8ZM641 75l62-48 89 54-67-27-12-14-8 19-13-6-21 17 7-13Z"
      />
      <path
        fill="#364d71"
        d="M0 100L195 42 406 110 457 97 530 127 710 85 810 45V200H0Z"
      />
      {trees(200, 34, 167, 67, "#293f5f")}
      <path fill="#93adc8" d="M0 200V127Q183 80 440 152T810 117V200Z" />
      <path fill="#d2deea" d="M291 200Q483 155 604 149T810 160V200Z" />
      <g transform="translate(543 105)">
        <path fill="#1d304c" d="M0 55V26L24 0H71L94 27V49Z" />
        <path fill="#3a4966" d="M0 55V26L24 0 47 26V52Z" />
        <path d="M54 11V-3H63V11Z" fill="#182b42" />
        <path d="M-6 29 21-3H73L99 25H44L23 4-2 30Z" fill="#edf2fa" />
        <path
          d="M10 30H20V41H10ZM28 30H38V51H28ZM57 29H68V40H57ZM77 29H87V40H77Z"
          fill="#ffbb6b"
        />
        <path
          stroke="#fff"
          strokeOpacity=".55"
          strokeWidth="3"
          fill="none"
          d="M58-9q13-9 4-15t9-13"
        />
      </g>
      <path fill="#637fa1" d="M0 200V166Q416 148 530 177T810 151V200Z" />
      {trees(675, 9, 207, 149, "#142841")}
      {trees(232, 14, 212, 107, "#172d4b")}
      {Array.from({ length: 76 }, (_, i) => (
        <circle
          key={i}
          cx={(i * 229) % 810}
          cy={(i * i * 37) % 197}
          r={i % 4 === 0 ? 1.6 : 0.85}
          fill="white"
          opacity=".72"
        />
      ))}
      <rect width="810" height="200" fill="url(#fade)" />
    </svg>
  );
}
function Trend({ x }: { x: Item }) {
  const a = x.samples!,
    max = Math.max(...a, Number(x.before)) * 1.12,
    pts = a
      .map((v, i) =>
        [(i * 400) / (a.length - 1), 80 - (75 * v) / max].join(","),
      )
      .join(" "),
    y = 80 - (75 * Number(x.before)) / max;
  return (
    <div className="trend">
      <div className="row">
        <b>Demand history</b>
        <small>Baseline {x.before}</small>
      </div>
      <svg
        viewBox="0 0 400 85"
        width="100%"
        aria-label="Sampled demand against original capacity"
        role="img"
      >
        <defs>
          <linearGradient id="area" x2="0" y2="1">
            <stop stopColor="#5c81ee" stopOpacity=".32" />
            <stop offset="1" stopColor="#5c81ee" stopOpacity="0" />
          </linearGradient>
        </defs>
        <polygon points={"0,85 " + pts + " 400,85"} fill="url(#area)" />
        <path d={"M0 " + y + "H400"} stroke="#98a5ba" strokeDasharray="4 4" />
        <polyline
          points={pts}
          stroke="#4668ce"
          fill="none"
          strokeWidth="2.3"
          strokeLinejoin="round"
        />
      </svg>
      <div className="row">
        <small>{a.length} samples</small>
        <small>Latest {a[a.length - 1]}</small>
      </div>
    </div>
  );
}
function Resource({ x }: { x: Item }) {
  return (
    <span className={"resource " + x.kind}>
      {x.kind === "Lambda" ? (
        "λ"
      ) : x.kind === "EventBridge" ? (
        <CalendarClock size={18} />
      ) : (
        <Layers size={18} />
      )}
    </span>
  );
}
function Badge({ s }: { s: string }) {
  return (
    <span className={"badge " + s}>
      <i />
      {s}
    </span>
  );
}
function showReview() {
  document
    .querySelector("aside")
    ?.scrollIntoView({ behavior: "smooth", block: "start" });
}

function Story({ x }: { x: Item }) {
  const alarm = x.kind === "CloudWatch";
  const job = x.kind === "EventBridge" || alarm;
  const unit = x.kind === "Lambda" ? "requests at once" : "servers";
  const recent = x.samples?.slice(-6);
  const peak = recent?.length === 6 ? Math.max(...recent) : null;
  const changed = job
    ? alarm
      ? "Someone muted the alarm’s actions. The alarm still checks for errors."
      : "The team paused this scheduled job."
    : x.kind === "Lambda"
      ? `The team raised capacity from ${x.before} to ${x.after} simultaneous requests.`
      : `The team raised the minimum server count from ${x.before} to ${x.after}.`;
  const signals: Record<string, string> = {
    Pending: "The reason and review time are still missing.",
    Blocked:
      x.title === "Later change detected"
        ? x.current !== x.after
          ? `Someone changed the setting again to ${x.current}. The old plan is out of date.`
          : "A later edit could make the original plan unsafe."
        : x.detail,
    Scheduled: `The team chose ${fmt(x.due || x.at)} IST to review this change.`,
    Resolved: x.detail,
  };
  const next: Record<string, string> = {
    Restore: alarm
      ? "Check whether maintenance is over before enabling alarm actions."
      : job
        ? "Check that it’s time to restart the job. You decide whether to enable it."
        : `Review a return to ${x.before} to avoid paying for unused capacity. Nothing changes without your approval.`,
    Extend:
      "Keep the extra capacity for now. Set a later date to check demand again.",
    Blocked:
      "Restore is blocked. Ask the owner to verify the latest settings first.",
    Pending:
      "Record the reason and pick a review date so the pause isn’t forgotten.",
    Scheduled:
      "Leave it in place for now. Hand it over if you’ll be away when it’s due.",
    Resolved:
      "No further action is due. You can inspect the decision in the change history.",
  };
  return (
    <section className="story" aria-label="Selected change explained">
      <div className="storyHeader">
        <b>{x.name}</b>
        <span>{x.reason || "New change detected"}</span>
        <button onClick={showReview}>
          View details <ArrowRight size={14} />
        </button>
      </div>
      <div className="steps">
        {[
          [
            "What changed",
            changed + " " + (x.reason ? "" : "The reason is still unknown."),
          ],
          [
            "What we found",
            signals[x.status] ??
              (alarm
                ? "The review is due and alarm actions are still muted."
                : undefined) ??
              (job
                ? "The review date has arrived and the job is still paused."
                : `Demand peaked at ${peak} ${unit} in the last six readings. The original capacity was ${x.before}.`),
          ],
          ["What to do next", next[x.status] ?? x.detail],
        ].map(([title, body], i) => (
          <div key={title}>
            <b>
              <span>{i + 1}</span>
              {title}
            </b>
            <p>{body}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
const gemmaModel = "gemma3:4b";

function DraftReview({ token, model }: { token: string; model?: string }) {
  const [note, setNote] = useState("");
  const [status, report] = useState("");
  const [pending, setPending] = useState(false);
  async function draft(form: HTMLFormElement) {
    setPending(true);
    try {
      const res = await fetch("/api/propose", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Session": token },
        body: JSON.stringify({ note }),
      });
      const data = await res.json();
      if (!res.ok || !data.due) {
        report(data.question || data.error || "Set a date manually.");
        return;
      }
      const due = form.elements.namedItem("dueLocal") as HTMLInputElement;
      due.value = data.due.slice(0, 16);
      (form.elements.namedItem("due") as HTMLInputElement).value =
        due.value + ":00+05:30";
      (form.elements.namedItem("reason") as HTMLTextAreaElement).value =
        data.reason;
      report(
        (data.source === "ollama" ? "Gemma 3 4B · " : "") +
          "Draft ready. Check the time and reason before saving.",
      );
    } catch {
      report("Draft unavailable. Fill in the fields below.");
    } finally {
      setPending(false);
    }
  }
  return (
    <details className="draft">
      <summary>Fill from a note</summary>
      <label>
        {model === gemmaModel
          ? "Local date helper · Gemma 3 4B for unmatched notes"
          : model
            ? "Note may be sent to Bedrock"
            : "Local date helper"}
        <input
          value={note}
          onChange={(e) => setNote(e.target.value)}
          maxLength={500}
          placeholder="Until 10 AM tomorrow for the sale"
        />
      </label>
      <button
        type="button"
        disabled={!note.trim() || pending}
        onClick={(e) => draft(e.currentTarget.form!)}
      >
        {pending ? "Reading…" : "Draft review"}
      </button>
      <small role="status">{status}</small>
    </details>
  );
}
function SlackSetup({ d, refresh }: { d: Data; refresh: () => void }) {
  const [msg, report] = useState("");
  const [pending, wait] = useState(false);
  return (
    <details className="brief">
      <summary>Connect Slack · optional</summary>
      <p>
        Choose a private test channel when you{" "}
        <a href="https://api.slack.com/apps" target="_blank" rel="noreferrer">
          create an incoming webhook
        </a>
        . Paste its URL here. The local server keeps it in memory until restart.
        Connecting sends no message.
      </p>
      <form
        method="post"
        onSubmit={async (e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const webhook = String(
            new FormData(form).get("webhook") || "",
          ).trim();
          form.reset();
          wait(true);
          try {
            const res = await fetch("/api/connect-slack", {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
                "X-Session": d.token,
              },
              body: JSON.stringify({ webhook }),
            });
            const result = await res.json();
            if (!res.ok) throw Error(result.error);
            refresh();
          } catch (e) {
            report(e instanceof Error ? e.message : "Connection failed.");
          } finally {
            wait(false);
          }
        }}
      >
        <label>
          Slack incoming webhook
          <input
            required
            type="password"
            name="webhook"
            autoComplete="off"
            maxLength={512}
            placeholder="https://hooks.slack.com/services/…"
          />
        </label>
        <button disabled={pending}>Use for this session</button>
        <small role="status">{msg}</small>
      </form>
    </details>
  );
}
function Brief({ d, x }: { d: Data; x: Item }) {
  const [preview, setPreview] = useState<{ text: string; draft: string }>();
  const [pending, setPending] = useState(false);
  const [message, report] = useState("");
  async function request(send = false, ai = false) {
    setPending(true);
    report("");
    if (!send) setPreview(undefined);
    try {
      const res = await fetch(send ? "/api/slack" : "/api/brief", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Session": d.token },
        body: JSON.stringify(
          send ? { draft: preview?.draft } : { id: x.id, rev: d.rev, ai },
        ),
      });
      const data = await res.json();
      if (!res.ok) throw Error(data.error);
      if (send) report("Delivered to Slack.");
      else setPreview(data);
    } catch (e) {
      report(e instanceof Error ? e.message : "Request failed.");
    } finally {
      if (send) setPreview(undefined);
      setPending(false);
    }
  }
  return (
    <details className="brief">
      <summary>
        Slack handover{" "}
        <small>{d.slack ? "Webhook configured" : "Preview only"}</small>
      </summary>
      <p>
        Prepare a shift update with the decision, evidence and suggested cover.
      </p>
      <div className="buttons">
        <button disabled={pending} onClick={() => request()}>
          Draft locally
        </button>
        {(d.model || d.localAI) && (
          <button disabled={pending} onClick={() => request(false, true)}>
            {d.model === gemmaModel
              ? "Draft with Gemma 3 4B"
              : d.model
                ? "Draft with Bedrock"
                : "Match review question locally"}
          </button>
        )}
      </div>
      {d.model === gemmaModel ? (
        <small>
          Ollama runs on this computer. Check the question before sharing.
        </small>
      ) : (
        d.model && (
          <small>
            Bedrock receives the reason and change evidence. Usage may incur
            charges.
          </small>
        )
      )}
      {preview && (
        <>
          <pre>{preview.text}</pre>
          <div className="buttons">
            <button
              disabled={pending}
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(preview.text);
                  report("Copied.");
                } catch {
                  report("Select the preview text to copy it.");
                }
              }}
            >
              Copy brief
            </button>
            {d.slack && (
              <button
                className="primary"
                disabled={pending}
                onClick={() => request(true)}
              >
                Send to Slack
              </button>
            )}
          </div>
          <small>
            {d.slack
              ? "Check names and sensitive details before sending to the configured channel. Preview expires in five minutes."
              : d.slackSetup
                ? "Open Connect Slack above the queue to configure delivery."
                : "Sending is disabled. Start the server with --slack and a configured webhook to enable delivery."}
          </small>
        </>
      )}
      <div role="status">{pending ? "Working…" : message}</div>
    </details>
  );
}

function matches(x: Item, filter: string, now: string) {
  if (filter === "All") return true;
  if (filter === "Restored") return !!x.restored_by_operator;
  if (filter === "Open") return x.status !== "Resolved";
  if (filter === "Critical") return x.risk === "Critical";
  if (filter === "Overdue")
    return (
      x.status !== "Resolved" && !!x.due && Date.parse(x.due) < Date.parse(now)
    );
  return x.status === filter;
}
const metrics = ["Open", "Overdue", "Blocked", "Critical", "Restored"];
function Shift({
  d,
  pick,
  filter,
}: {
  d: Data;
  pick: (name: string) => void;
  filter: string;
}) {
  const [report, setReport] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState("");
  async function draft(ai: boolean) {
    setBusy(true);
    setCopied("");
    try {
      const r = await fetch("/api/shift", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Session": d.token },
        body: JSON.stringify({ rev: d.rev, ai }),
      });
      const j = await r.json();
      setReport(
        r.ok
          ? j.source + "\n" + j.text
          : j.error || "Refresh the server to use shift summaries.",
      );
    } catch {
      setReport("Refresh to try again.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="pulse">
      <div className="gauges">
        {metrics.map((title) => {
          const rows = d.items.filter((x) => matches(x, title, d.now));
          return (
            <button
              key={title}
              disabled={!rows.length}
              aria-pressed={filter === title}
              onClick={() => pick(filter === title ? "All" : title)}
              title={"Filter by " + title.toLowerCase() + " changes"}
            >
              <strong>{rows.length}</strong>
              {title}
            </button>
          );
        })}
      </div>
      <button
        className="primary"
        disabled={busy}
        onClick={() => (report ? setReport("") : draft(false))}
      >
        <Layers size={16} />
        {busy ? "Preparing…" : report ? "Close summary" : "Shift summary"}
      </button>
      {report && (
        <div className="digest">
          <pre role="status">{report}</pre>
          <button
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(report);
                setCopied("Copied");
              } catch {
                setCopied("Select text to copy");
              }
            }}
          >
            {copied || "Copy summary"}
          </button>
          {(d.model || d.localAI) && (
            <button disabled={busy} onClick={() => draft(true)}>
              {d.model === gemmaModel
                ? "Summarize with Gemma 3 4B"
                : d.model
                  ? "Summarize evidence with Bedrock · fees may apply"
                  : "Highlight distinct evidence locally"}
            </button>
          )}
        </div>
      )}
    </section>
  );
}

function App() {
  const [d, set] = useState<Data>(),
    [id, select] = useState(""),
    [filter, choose] = useState("All"),
    [q, search] = useState(""),
    [view, tab] = useState("Changes"),
    [dialog, open] = useState(""),
    [busy, wait] = useState(false),
    [err, error] = useState(""),
    [notice, tell] = useState("");
  const demo = d?.mode === "Demo";
  async function run(action = "", fields: Record<string, unknown> = {}) {
    wait(true);
    error("");
    tell("");
    try {
      const r = await fetch(
        action ? "/api/action" : "/api/state",
        action
          ? {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
                "X-Session": d!.token,
              },
              body: JSON.stringify({ id, ...fields, rev: d!.rev, action }),
            }
          : {},
      );
      const data = await r.json();
      if (!r.ok) throw Error(data.error);
      set(data);
      open("");
      if (action && fields.id) {
        choose("All");
        select(String(fields.id));
        search("");
      }
      if (!action && d && data.items[0]?.id !== d.items[0]?.id)
        select(data.items[0]?.id || "");
      if (!d || action === "detect" || action === "reset") {
        const example =
          !d && data.mode === "Demo"
            ? data.items.find(
                (item: Item) =>
                  item.name === "checkout-api" && item.status === "Restore",
              )
            : undefined;
        select(example?.id || data.items[0]?.id || "");
        choose("All");
        search("");
        tab("Changes");
      }
      if (action)
        tell(
          {
            restore: "Restoration verified",
            confirm: "Review scheduled",
            extend: "Review extended",
            detect: "New demo change detected",
            handover: "Handover recorded",
            advance: "Demo clock advanced one day",
            reset: "Demo reset",
            conflict: "Conflicting edit recorded",
            keep: "Review closed",
          }[action] || "Updated",
        );
    } catch (e) {
      error(String((e as Error).message));
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    run();
  }, []);
  useEffect(() => {
    if (d?.mode !== "AWS" || dialog || busy || err) return;
    const timer = setTimeout(() => run(), 30000);
    return () => clearTimeout(timer);
  }, [d, dialog, busy, err, id]);
  useEffect(() => {
    const t = setTimeout(() => tell(""), 3200);
    return () => clearTimeout(t);
  }, [notice]);
  useEffect(() => {
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape") open("");
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  if (!d)
    return (
      <main>
        {err || "Opening the change desk…"}{" "}
        {err && <button onClick={() => run()}>Retry</button>}
      </main>
    );
  const list = d.items.filter(
    (x) =>
      matches(x, filter, d.now) &&
      [x.name, x.owner, x.kind]
        .join(" ")
        .toLowerCase()
        .includes(q.toLowerCase()) &&
      (view !== "Handover" || x.status !== "Resolved"),
  );
  if (metrics.includes(filter)) list.sort((a, b) => b.score - a.score);
  const x = list.find((v) => v.id === id) ?? list[0];
  const openCount = d.items.filter((v) => v.status !== "Resolved").length;
  function changeTab(t: string) {
    tab(t);
    choose("All");
    search("");
    select(
      d!.items.find((v) => v.status !== "Resolved")?.id ||
        d!.items[0]?.id ||
        "",
    );
  }
  const now = new Date(d.now);
  const initialDue = x
    ? new Date(
        Math.max(now.getTime(), Date.parse(x.due || d.now)) + 29.5 * 3600000,
      )
        .toISOString()
        .slice(0, 16)
    : "";
  const labels: Record<string, string> = {
    restore: "Approve restoration",
    extend: "Extend review",
    confirm: "Set a review",
    keep: "Keep current setting",
    handover: "Hand over change",
    reset: "Reset demo",
    conflict: "Simulate another edit",
  };
  return (
    <>
      <header>
        <div className="wrap bar">
          <div className="brand">
            <span>
              <AlarmClockCheck size={23} />
            </span>
            JustForNow
          </div>
          <nav>
            {["Changes", "Handover", "Activity"].map((v, i) => {
              const Icon = [Inbox, Users, History][i];
              return (
                <button
                  key={v}
                  className={v === view ? "active" : ""}
                  onClick={() => changeTab(v)}
                >
                  <Icon size={16} />
                  {v}
                </button>
              );
            })}
          </nav>
          <div className="row mode">
            {demo ? <Monitor size={15} /> : <Cloud size={15} />}{" "}
            {demo ? "Local demo" : "AWS sandbox"}
          </div>
          <div className="avatar">{demo ? "AB" : "OP"}</div>
        </div>
      </header>
      <main className="wrap">
        <section className="hero">
          <Scene />
          <div className="inner">
            <div className="eyebrow">
              <Snowflake size={15} />{" "}
              {demo ? "CHRISTMAS SALE · INTERACTIVE DEMO" : "AWS SANDBOX"}
            </div>
            <h1>
              {view === "Changes"
                ? "Track temporary AWS changes"
                : view === "Activity"
                  ? "Activity log"
                  : "Hand over unfinished changes"}
            </h1>
            <p>
              {view === "Changes"
                ? demo
                  ? "The holiday rush is over. See what changed, who owns it and whether it’s safe to restore."
                  : "Track paused reports and muted alarm actions. Check the reason, deadline and any later edits before restoring settings."
                : view === "Activity"
                  ? "A record of decisions, edits and approvals."
                  : "Assign a teammate and leave clear instructions."}
            </p>
          </div>
        </section>
        {view === "Changes" && x && <Story x={x} />}
        <section className="toolbar">
          <div className="time">
            <Clock3 size={17} />
            {fmt(d.now)} IST{" "}
            <small>{demo ? "Demo clock" : "Last checked"}</small>
          </div>
          <div className="actions">
            {demo ? (
              <>
                <button
                  title="Reset demo"
                  aria-label="Reset demo"
                  onClick={() => open("reset")}
                >
                  <RotateCcw size={16} />
                </button>
                <button disabled={busy} onClick={() => run("advance")}>
                  <FastForward size={15} />
                  Skip ahead 1 day
                </button>
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => run("detect")}
                >
                  <Plus size={17} />
                  Simulate a paused job
                </button>
              </>
            ) : (
              <button disabled={busy} onClick={() => run()}>
                <RefreshCw size={16} />
                Check AWS
              </button>
            )}
          </div>
        </section>
        {d.slackSetup && <SlackSetup d={d} refresh={() => run()} />}
        <Shift
          key={d.rev + ":" + d.items.map((v) => v.status).join()}
          d={d}
          filter={filter}
          pick={(name) => {
            changeTab("Changes");
            choose(name);
            select("");
          }}
        />
        {err && !dialog && (
          <p className="warn">
            {err} <button onClick={() => run()}>Refresh</button>
          </p>
        )}
        {view === "Activity" ? (
          <section className="card logs">
            <h2>All events</h2>
            {d.history.map((a, i) => (
              <button
                className="log"
                key={i}
                onClick={() => {
                  changeTab("Changes");
                  select(a.id);
                }}
              >
                <small>{fmt(a.at)} IST</small>
                <b>{a.name}</b>
                <span>{a.message}</span>
              </button>
            ))}
          </section>
        ) : (
          <div className="grid">
            <section className="card queue">
              <div className="row heading">
                <h2>
                  {view === "Changes"
                    ? `${metrics.includes(filter) ? filter + " changes · " + list.length : "Tracked changes · " + openCount + " open"}`
                    : "Open assignments"}
                </h2>
                <label className="search">
                  <Search size={15} />
                  <input
                    placeholder="Search resources"
                    value={q}
                    onChange={(e) => {
                      search(e.target.value);
                      select("");
                    }}
                  />
                </label>
              </div>
              <div className="filters">
                {[
                  "All",
                  "Pending",
                  "Restore",
                  "Extend",
                  "Blocked",
                  "Scheduled",
                  "Resolved",
                ]
                  .filter(
                    (t) =>
                      t === "All" ||
                      (d.items.some((v) => v.status === t) &&
                        (view !== "Handover" || t !== "Resolved")),
                  )
                  .map((t) => (
                    <button
                      key={t}
                      className={filter === t ? "selected" : ""}
                      onClick={() => {
                        choose(t);
                        select("");
                      }}
                    >
                      {t}{" "}
                      <span>
                        {
                          d.items.filter(
                            (v) =>
                              (t === "All" || v.status === t) &&
                              (view !== "Handover" || v.status !== "Resolved"),
                          ).length
                        }
                      </span>
                    </button>
                  ))}
              </div>
              <div className="entry columns">
                <span>Resource &amp; owner</span>
                <span>Before → After</span>
                <span>Review</span>
                <span>Decision</span>
              </div>
              {list.map((v) => (
                <button
                  key={v.id}
                  className={"entry " + (v.id === x?.id ? "chosen" : "")}
                  onClick={() => {
                    select(v.id);
                    if (view === "Handover") showReview();
                    else
                      document.querySelector(".story")?.scrollIntoView({
                        block: "nearest",
                        behavior: "smooth",
                      });
                  }}
                >
                  <div className="resourceName">
                    <Resource x={v} />
                    <div>
                      <b>{v.name}</b>
                      <small>
                        {v.owner}{" "}
                        {v.risk && (
                          <span className={"rank " + v.risk}> · {v.risk}</span>
                        )}
                      </small>
                    </div>
                  </div>
                  <span className="pair">
                    {v.before}
                    <ArrowRight size={13} />
                    {v.after}
                  </span>
                  <span className="review">{when(v, d.now)}</span>
                  <Badge s={v.status} />
                  <ChevronRight size={15} />
                </button>
              ))}
              {!list.length && (
                <p className="empty">
                  {demo
                    ? "No matching changes."
                    : "No matching changes. Check the filters or refresh AWS."}
                </p>
              )}
              <footer>
                {demo
                  ? "Sample resources only. No AWS changes will be made."
                  : "Local records · Checks every 30s while idle · " +
                    (d.writes ? "Sandbox enable allowed" : "Read-only")}
              </footer>
            </section>
            {x && (
              <aside className="card" key={x.id}>
                <div className="row">
                  <h2>Change details</h2>
                  <Badge s={x.status} />
                </div>
                <div className="resourceName large">
                  <Resource x={x} />
                  <div>
                    <h3>{x.name}</h3>
                    <small>
                      {x.kind} ·{" "}
                      {x.kind === "Lambda"
                        ? "Requests ready to run at once"
                        : x.kind === "EC2"
                          ? "Minimum number of servers"
                          : x.kind === "CloudWatch"
                            ? "Alarm actions"
                            : "Scheduled job"}
                    </small>
                  </div>
                </div>
                <div className="numbers">
                  {["Before", "Changed to", "Now"].map((v, i) => (
                    <div key={v}>
                      <small>{v}</small>
                      <strong>{[x.before, x.after, x.current][i]}</strong>
                    </div>
                  ))}
                </div>
                {x.risk && (
                  <details className="urgency">
                    <summary>
                      Review priority · {x.risk} · {x.score}/100
                    </summary>
                    <p>
                      Open changes start at 20. Add 60 if blocked, 35 for a
                      muted alarm or elevated demand, and 25 for a missing or
                      due review. Scores stop at 100. Closed changes score zero.
                    </p>
                  </details>
                )}
                <p className="reason">
                  <b>Why it changed · </b>
                  {x.reason || "No reason recorded yet."}
                </p>
                <div className="meta">
                  <UserRound size={15} />
                  {x.owner}
                  <CalendarClock size={15} />
                  {x.due ? fmt(x.due) + " IST" : "Unset"}
                </div>
                {x.note && <p>Handover · {x.note}</p>}

                <div className={"advice " + x.status}>
                  {x.status === "Blocked" ? (
                    <ShieldAlert size={19} />
                  ) : x.status === "Extend" ? (
                    <CirclePause size={19} />
                  ) : (
                    <CircleCheck size={19} />
                  )}
                  <div>
                    <b>{x.title}</b>
                    <p>{x.detail}</p>
                  </div>
                </div>
                {!demo && !x.evidence && x.status !== "Resolved" && (
                  <p>
                    Waiting for CloudTrail evidence. Check AWS again before
                    restoring.
                  </p>
                )}
                {x.status !== "Resolved" && (
                  <div className="buttons">
                    {view === "Handover" && (
                      <button
                        className="primary"
                        onClick={() => open("handover")}
                      >
                        <ArrowRightLeft size={15} />
                        Hand over
                      </button>
                    )}
                    {x.status === "Restore" && (
                      <button
                        disabled={!demo && (!d.writes || !x.evidence)}
                        className="primary"
                        onClick={() => open("restore")}
                      >
                        Review before restoring <ArrowUpRight size={15} />
                      </button>
                    )}
                    {x.status === "Pending" && (
                      <button
                        className="primary"
                        onClick={() => open("confirm")}
                      >
                        Set review
                      </button>
                    )}
                    {["Restore", "Extend", "Scheduled"].includes(x.status) && (
                      <button onClick={() => open("extend")}>Extend</button>
                    )}
                    {view !== "Handover" && (
                      <button onClick={() => open("handover")}>
                        Hand over
                      </button>
                    )}
                    {demo && (
                      <button onClick={() => open("keep")}>Accept as is</button>
                    )}
                  </div>
                )}
                {demo &&
                  ["Restore", "Scheduled", "Extend"].includes(x.status) && (
                    <button className="link" onClick={() => open("conflict")}>
                      Simulate a conflicting edit
                    </button>
                  )}
                {x.status !== "Resolved" && (
                  <Brief key={x.id + d.rev + x.status + d.slack} d={d} x={x} />
                )}
                {!!x.precedents?.length && (
                  <details>
                    <summary>
                      Similar restorations · {x.precedents.length}
                    </summary>
                    {x.precedents.map((m, i) => (
                      <p key={i}>
                        <b>{m.name}</b> · {m.owner}
                        <br />
                        {m.same
                          ? "Same resource"
                          : "Shared terms · " + m.shared.join(", ")}
                        <small>Change opened {fmt(m.at)} IST</small>
                      </p>
                    ))}
                  </details>
                )}
                {x.samples && <Trend x={x} />}
                <details>
                  <summary>Incident timeline</summary>
                  {d.history
                    .filter((a) => a.id === x.id)
                    .map((a, i) => (
                      <details className="moment" key={i}>
                        <summary>
                          {fmt(a.at)} IST · {a.message.split(". ")[0]}
                        </summary>
                        <p>{a.message}</p>
                      </details>
                    ))}
                </details>
              </aside>
            )}
          </div>
        )}
        {notice && (
          <div role="status" className="toast">
            {notice}
          </div>
        )}
        {dialog && (
          <div className="overlay">
            <form
              role="dialog"
              aria-label={labels[dialog]}
              onSubmit={(e) => {
                e.preventDefault();
                if (!busy)
                  run(dialog, {
                    ...Object.fromEntries(new FormData(e.currentTarget)),
                    id: x?.id,
                    approved: true,
                  });
              }}
            >
              <div className="row">
                <h2>{labels[dialog]}</h2>
                <button
                  type="button"
                  aria-label="Close"
                  onClick={() => {
                    open("");
                    error("");
                  }}
                >
                  <X size={16} />
                </button>
              </div>
              {dialog === "reset" ? (
                <p>
                  Discard local demo edits and restart the Christmas sale
                  scenario?
                </p>
              ) : (
                x && (
                  <>
                    <h3>{x.name}</h3>
                    {dialog === "restore" && (
                      <p>
                        {demo
                          ? "Simulate restoring"
                          : "Restore the live sandbox setting from"}{" "}
                        {x.current} → {x.before}? Confirm you have checked the
                        workload and dependencies.
                      </p>
                    )}
                    {dialog === "conflict" && (
                      <p>
                        Another engineer will edit this resource. JustForNow
                        will block the original restoration.
                      </p>
                    )}
                    {dialog === "keep" && (
                      <p>Close this review and leave the resource unchanged?</p>
                    )}
                    {dialog === "handover" && (
                      <>
                        <label>
                          New owner
                          <select name="owner">
                            {(
                              x.candidates ??
                              d.team
                                .filter((v) => v !== x.owner)
                                .map((owner) => ({ owner, open: 0, basis: "" }))
                            ).map((v) => (
                              <option key={v.owner} value={v.owner}>
                                {v.owner} · {v.open} open
                              </option>
                            ))}
                          </select>
                        </label>
                        <label>
                          {x.candidates?.length ? (
                            <small>
                              Suggested · {x.candidates[0].owner}.{" "}
                              {x.candidates[0].basis}. {x.candidates[0].open}{" "}
                              open changes.
                            </small>
                          ) : null}
                          Instructions
                          <textarea
                            name="note"
                            required
                            maxLength={300}
                            placeholder="What should they check?"
                          />
                        </label>
                        <p>
                          This updates the assignment. No direct message will be
                          sent.
                        </p>
                      </>
                    )}
                    {["confirm", "extend"].includes(dialog) && (
                      <>
                        <DraftReview token={d.token} model={d.model} />
                        <label>
                          Review date and time (IST)
                          <input
                            type="datetime-local"
                            name="dueLocal"
                            required
                            defaultValue={initialDue}
                            onChange={(e) =>
                              ((
                                e.target.form!.elements.namedItem(
                                  "due",
                                ) as HTMLInputElement
                              ).value = e.target.value + ":00+05:30")
                            }
                          />
                          <input
                            type="hidden"
                            name="due"
                            defaultValue={initialDue + ":00+05:30"}
                          />
                        </label>
                        <label>
                          Reason
                          <textarea
                            name="reason"
                            required
                            maxLength={300}
                            defaultValue={x.reason}
                            placeholder="Why is this change needed?"
                          />
                        </label>
                      </>
                    )}
                  </>
                )
              )}
              {err && <p className="warn">{err}</p>}
              <button className="primary" disabled={busy}>
                {busy ? "Checking…" : labels[dialog]}
              </button>
            </form>
          </div>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
