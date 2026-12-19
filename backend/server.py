"""Local operator console. Demo and connected sessions never share state."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse, json, mimetypes, secrets, sqlite3, threading, logging
from .engine import seed, update, assess
from .aws import Sandbox
from .intent import proposal
from . import gemma
from .recommend import enrich

from .brief import Drafts, priority, shift_summary, validate_hook
import os

drafts = Drafts()
hook = None
setup_slack = False
model = None
bedrock = None

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend" / "dist"
lock = threading.Lock()
token = secrets.token_urlsafe(32)


def transact(data):
    with lock:
        if aws:
            from .cloud import transact as connected, Journal

            s = connected(aws, Journal(aws.table), data, writes)
        else:
            with sqlite3.connect(db) as conn:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS states(id INTEGER PRIMARY KEY, data TEXT)"
                )
                row = conn.execute("SELECT data FROM states WHERE id=1").fetchone()
                s = json.loads(row[0]) if row else seed()
                if data is not None:
                    if data.get("rev") != s["rev"]:
                        raise ValueError("The state changed. Refresh before acting.")
                    update(s, data)
                    s["rev"] += 1
                conn.execute(
                    "INSERT OR REPLACE INTO states VALUES(1,?)", (json.dumps(s),)
                )
    enrich(s)
    for x in s["items"]:
        x["status"], x["title"], x["detail"] = assess(x, s["now"])
        x["risk"], x["score"] = priority(x, s["now"])
    return {k: s[k] for k in ("now", "mode", "items", "history", "team", "rev")} | dict(
        token=token,
        writes=writes,
        model=model,
        localAI=not model,
        slack=bool(hook),
        slackSetup=setup_slack and not hook,
    )


class Handler(BaseHTTPRequestHandler):
    def send(self, status, obj):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != host:
            return self.send(403, {"error": "Use the printed local URL."})
        if self.path == "/api/state":
            return self.api()
        file = (DIST / (self.path[1:].split("?")[0] or "index.html")).resolve()
        if not file.is_relative_to(DIST) or not file.is_file():
            return self.send_error(404)
        body = file.read_bytes()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            mimetypes.guess_type(str(file))[0] or "application/octet-stream",
        )
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if (
            self.path
            not in (
                "/api/action",
                "/api/propose",
                "/api/brief",
                "/api/slack",
                "/api/connect-slack",
                "/api/shift",
            )
            or self.headers.get("Host") != host
            or self.headers.get("Origin") != "http://" + host
            or self.headers.get("X-Session") != token
        ):
            return self.send(403, {"error": "Refresh your session."})
        self.api(True)

    def api(self, post=False):
        global hook, drafts
        try:
            body = None
            if post:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length < 4096:
                    raise ValueError("Invalid request size")
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise ValueError("Invalid request")
            if self.path == "/api/connect-slack":
                with lock:
                    if not setup_slack or hook or set(body) != {"webhook"}:
                        raise ValueError(
                            "Slack setup is unavailable. Refresh the dashboard."
                        )
                    validate_hook(body["webhook"])
                    drafts = Drafts()
                    hook = body["webhook"]
                return self.send(200, {"configured": True})
            if self.path == "/api/shift":
                if set(body) != {"rev", "ai"} or type(body["ai"]) is not bool:
                    raise ValueError("Specify the revision and draft type.")
                state = transact(None)
                if body["rev"] != state["rev"]:
                    raise ValueError("Refresh before drafting.")
                return self.send(
                    200,
                    shift_summary(
                        state,
                        bedrock if body["ai"] else None,
                        (model or "local-embeddings") if body["ai"] else None,
                    ),
                )
            if self.path == "/api/brief":
                if set(body) != {"id", "rev", "ai"} or type(body["ai"]) is not bool:
                    raise ValueError("Expected a change, revision and AI preference.")
                state = transact(None)
                item = next((x for x in state["items"] if x["id"] == body["id"]), None)
                if (
                    not item
                    or item["status"] == "Resolved"
                    or state["rev"] != body["rev"]
                ):
                    raise ValueError("Refresh the change before drafting.")
                return self.send(
                    200,
                    drafts.preview(
                        state,
                        item,
                        bedrock if body["ai"] else None,
                        (model or "local-embeddings") if body["ai"] else None,
                    ),
                )
            if self.path == "/api/slack":
                if (
                    not hook
                    or set(body) != {"draft"}
                    or not isinstance(body["draft"], str)
                ):
                    raise ValueError("A configured webhook and preview are required.")
                return self.send(200, drafts.send(body["draft"], transact(None), hook))
            if self.path == "/api/propose":
                if set(body) != {"note"}:
                    raise ValueError("Expected a note only.")
                state = transact(None)
                return self.send(
                    200, proposal(body["note"], state["now"], bedrock, model)
                )
            self.send(200, transact(body))
        except (ValueError, KeyError, TypeError) as exc:
            self.send(409, {"error": str(exc)})
        except Exception:
            logging.exception("Operation failed")
            self.send(
                502, {"error": "Could not verify the operation. See local server logs."}
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--aws-region")
    parser.add_argument("--allow-demo-enable", action="store_true")
    parser.add_argument("--port", type=int, default=8765)
    providers = parser.add_mutually_exclusive_group()
    providers.add_argument(
        "--ollama", action="store_true", help="Draft locally with Ollama and Gemma 3 4B"
    )
    providers.add_argument(
        "--bedrock-model", help="Opt in to paid Bedrock proposals for AWS mode"
    )
    parser.add_argument(
        "--slack",
        action="store_true",
        help="Enable confirmed posts via JFN_SLACK_WEBHOOK",
    )
    parser.add_argument(
        "--bedrock-region", help="Use Bedrock without connecting the sandbox"
    )
    parser.add_argument(
        "--setup-slack",
        action="store_true",
        help="Allow a one-time Slack webhook entry on the local dashboard",
    )
    args = parser.parse_args()
    setup_slack = args.setup_slack
    if args.slack:
        hook = os.getenv("JFN_SLACK_WEBHOOK")
        if not hook:
            parser.error("Set JFN_SLACK_WEBHOOK first")
        try:
            validate_hook(hook)
        except ValueError as exc:
            parser.error(str(exc))
    if args.ollama:
        model = gemma.MODEL
    elif args.bedrock_model:
        if not (args.bedrock_region or args.aws_region):
            parser.error("Choose an AWS region for Bedrock")
        import boto3

        model = args.bedrock_model
        from botocore.config import Config

        bedrock = boto3.client(
            "bedrock-runtime",
            region_name=args.bedrock_region or args.aws_region,
            config=Config(
                connect_timeout=3,
                read_timeout=12,
                retries={"mode": "adaptive", "total_max_attempts": 2},
            ),
        )
    aws = Sandbox(args.aws_region) if args.aws_region else None
    writes = bool(aws and args.allow_demo_enable)
    db = ROOT / "demo.db"
    host = f"127.0.0.1:{args.port}"
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"http://{host} · {'AWS sandbox' if aws else 'Local demo'}", flush=True)
    srv.serve_forever()
