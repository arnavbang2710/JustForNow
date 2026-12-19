"""Run against a real local Ollama daemon with disposable demo records."""

from pathlib import Path
from tempfile import TemporaryDirectory
from backend import gemma, server
from backend.brief import compose, shift_summary
from backend.intent import proposal


def main():
    with TemporaryDirectory() as tmp:
        server.db = Path(tmp) / "example.db"
        server.aws = None
        server.writes = False
        state = server.transact(None)
        blocked = next(x for x in state["items"] if x["status"] == "Blocked")
        summary = shift_summary(state, model=gemma.MODEL)
        print(summary["source"], summary["text"].splitlines()[1], flush=True)
        question = compose(state, blocked, model=gemma.MODEL).splitlines()[-1]
        print(question, flush=True)
        draft = proposal(
            "Review at 10 AM IST on 25 December 2026 because of holiday traffic.",
            "2026-12-23T09:00:00+05:30",
            model=gemma.MODEL,
        )
        print(draft, flush=True)
        if (
            summary["source"] != gemma.LABEL
            or gemma.LABEL not in question
            or draft.get("source") != "ollama"
            or draft.get("due") != "2026-12-25T10:00:00+05:30"
            or not draft.get("needs_confirmation")
        ):
            raise SystemExit(
                "A Gemma draft failed verification. Check ollama list and the outputs above."
            )
        if server.transact(None) != state:
            raise SystemExit("Unexpected demo state change")
        print("Verified three local drafts without changing the queue.")


if __name__ == "__main__":
    main()
