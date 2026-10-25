
import json
from pathlib import Path

from src.agent import propose_fix, create_diff
from src.tools import read_python_file


def main() -> None:
    issue = (
        "The divide function raises ZeroDivisionError when "
        "the denominator is zero. Raise ValueError instead, "
        "and preserve normal division behavior."
    )

    proposal = propose_fix(issue)
    original = read_python_file(proposal.file_path)

    print("\n--- EXPLANATION ---")
    print(proposal.explanation)

    print("\n--- PROPOSED DIFF ---")
    diff = create_diff(
        proposal.file_path,
        original,
        proposal.proposed_content,
    )
    print(diff or "No changes proposed.")

    print("\n--- SUGGESTED TESTS ---")
    for command in proposal.tests_to_run:
        print(f"- {command}")

    output_dir = Path("artifacts")
    output_dir.mkdir(exist_ok=True)

    output_file = output_dir / "proposed_patch.json"
    output_file.write_text(
        json.dumps(proposal.model_dump(), indent=2),
        encoding="utf-8",
    )

    print(f"\nProposal saved to: {output_file}")


if __name__ == "__main__":
    main()
