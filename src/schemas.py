
from pydantic import BaseModel, Field


class PatchProposal(BaseModel):
    needs_changes: bool = Field(
        description=(
            "True if a code change is necessary to fix the issue; "
            "False if the existing code already satisfies the requirement."
        )
    )

    file_path: str = Field(
        description="Relative path of the file to change"
    )
    proposed_content: str = Field(
        description="Complete proposed content of the file"
    )
    explanation: str = Field(
        description="Why the change fixes the reported issue"
    )
    tests_to_run: list[str] = Field(
        description="Suggested test commands"
    )
