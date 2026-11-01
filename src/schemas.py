
# from pydantic import BaseModel, Field


# class PatchProposal(BaseModel):
#     needs_changes: bool = Field(
#         description=(
#             "True if a code change is necessary to fix the issue; "
#             "False if the existing code already satisfies the requirement."
#         )
#     )

#     file_path: str = Field(
#         description="Relative path of the file to change"
#     )
#     proposed_content: str = Field(
#         description="Complete proposed content of the file"
#     )
#     explanation: str = Field(
#         description="Why the change fixes the reported issue"
#     )
#     tests_to_run: list[str] = Field(
#         description="Suggested test commands"
#     )


from pydantic import BaseModel, Field


class GeneratedTest(BaseModel):
    file_path: str = Field(
        description=(
            "Relative path for the new regression test file. "
            "Must be inside the repository's tests directory."
        )
    )

    content: str = Field(
        description="Complete, executable Python test-file contents."
    )

    explanation: str = Field(
        description="What bug or behavior this regression test verifies."
    )


class PatchProposal(BaseModel):
    needs_changes: bool = Field(
        description=(
            "True if a code change is necessary to fix the issue; "
            "False if the existing code already satisfies the requirement."
        )
    )

    file_path: str = Field(
        description="Relative path of the source file to change."
    )

    proposed_content: str = Field(
        description="Complete proposed content of the source file."
    )

    explanation: str = Field(
        description="Why the change fixes the reported issue."
    )

    tests_to_run: list[str] = Field(
        default_factory=list,
        description="Suggested test commands."
    )

    generated_tests: list[GeneratedTest] = Field(
        default_factory=list,
        description=(
            "New regression test files with complete Python contents. "
            "Return at least one relevant test when needs_changes is true."
        )
    )

