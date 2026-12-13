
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


class RepositoryConnectRequest(BaseModel):
    url: str = Field(
        min_length=15,
        max_length=500,
        description="Public GitHub repository URL.",
    )
    branch: str | None = Field(
        default=None,
        max_length=200,
        description="Optional branch to clone. Defaults to the repository's default branch.",
    )


class RepositoryResponse(BaseModel):
    repository_id: str
    name: str
    owner: str
    url: str
    branch: str
    local_path: str
    languages: list[str]
    status: str

