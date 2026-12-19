"""Create a small, self-contained SAM template for direct CloudFormation deployment."""

from pathlib import Path
from textwrap import indent


def render(root):
    modules = []
    for name in ("engine", "aws", "cloud"):
        src = (root / "backend" / f"{name}.py").read_text()
        if name == "engine":
            src = (
                src[: src.index("TEAM =")]
                + src[src.index("def timestamp") : src.index("def seed")]
                + src[src.index("def assess") :]
            )
        modules.append(
            "\n".join(
                line for line in src.splitlines() if not line.startswith("from .")
            )
        )
    code = "\n\n".join(modules)
    compile(code, "index.py", "exec")
    template = (root / "template.yaml").read_text()
    block = "      CodeUri: backend/\n      Handler: backend.cloud.handler"
    assert template.count(block) == 1
    return template.replace(
        block,
        "      Handler: index.handler\n      InlineCode: |\n"
        + indent(code, "        "),
    ).replace("    Metadata:\n      BuildMethod: makefile\n", "")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    out = root / ".aws-sam" / "inline.yaml"
    out.parent.mkdir(exist_ok=True)
    out.write_text(render(root))
