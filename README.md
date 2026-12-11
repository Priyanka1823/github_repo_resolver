# CodePilot --- AI-Powered Software Engineering Agent

CodePilot is an AI-assisted software engineering agent that helps
developers investigate repository issues, propose code fixes, review
changes, and verify them before they are committed.

It combines a **FastAPI backend**, **LangGraph agent workflow**,
**Gemini**, **Docker-based test execution**, **Git operations**, and a
**Streamlit dashboard**. A human approval step keeps the developer in
control before proposed changes are applied.

## Demo Video

Watch the CodePilot working demo here:

[CodePilot Demo Video](https://drive.google.com/file/d/1ifWRMyj40cRyVvBLj9Zz5dPn2XjGugzz/view?usp=sharing)


## Key Features

-   **Repository connection and cloning** --- connect a GitHub
    repository and prepare a local working copy.
-   **Repository exploration** --- browse repository structure, inspect
    files, view branches, and switch branches.
-   **AI-assisted issue resolution** --- submit a bug or development
    task and let the agent inspect the repository and propose a fix.
-   **Patch review** --- review generated code changes and the proposed
    diff before approving them.
-   **Human-in-the-loop approval** --- changes are not applied until a
    user approves the proposal.
-   **Isolated test verification** --- run tests in a Docker-based
    sandbox before accepting the result.
-   **Git workflow support** --- create and switch branches, commit
    changes, inspect Git history, and push a branch when GitHub
    credentials and permissions are configured.
-   **Rollback support** --- restore the affected file from its saved
    state and create a rollback commit.
-   **Task persistence** --- store task information and workflow
    checkpoints using SQLite.
-   **Git Integration:** --- Create local commits for approved fixes and rollback operations.
-   **GitHub Push:** --- Push fix commits and rollback commits to the connected GitHub repository.
-   **Rollback Support:** --- Restore the affected file to its previous state and create a rollback commit.

## Architecture

``` text
                 GitHub Repository
                         |
                         v
                Streamlit Dashboard
                         |
                    HTTP requests
                         |
                         v
                   FastAPI Backend
                         |
                         v
                  LangGraph Workflow
                         |
                         v
                    Gemini API
                         |
                         v
              Proposed Patch + Review
                         |
                  Human Approval
                         |
                         v
                 Repository Workspace
                         |
                         v
                Docker Test Sandbox
                         |
                         v
                Git Commit / Rollback
```

### Technology Stack

  -----------------------------------------------------------------------
  Component               Technology              Responsibility
  ----------------------- ----------------------- -----------------------
  Dashboard               Streamlit               Repository UI, task
                                                  status, patch review,
                                                  approval, and results

  Backend                 FastAPI                 API endpoints and
                                                  application services

  Agent orchestration     LangGraph               Coordinates the
                                                  issue-resolution
                                                  workflow

  LLM                     Google Gemini           Analyses code and
                                                  generates proposed
                                                  fixes

  Validation              Docker                  Runs tests in an
                                                  isolated container

  Version control         Git                     Branches, commits,
                                                  history, push, and
                                                  rollback

  Persistence             SQLite                  Stores task data and
                                                  workflow checkpoints

  Language                Python                  Backend, agent, and
                                                  application logic
  -----------------------------------------------------------------------

## How the Workflow Works

1.  **Connect a repository** --- provide a supported repository source
    and let CodePilot prepare the working copy.
2.  **Explore the codebase** --- inspect files and repository branches
    through the dashboard.
3.  **Create a task** --- describe the bug or issue that needs to be
    resolved.
4.  **Analyse and propose** --- the agent inspects relevant source files
    and asks Gemini to generate a proposed correction.
5.  **Review the diff** --- inspect the proposed changes before applying
    them.
6.  **Approve or reject** --- a human makes the decision. CodePilot does
    not apply the proposed patch before approval.
7.  **Verify** --- run the configured tests in the Docker sandbox and
    review the result.
8.  **Commit or roll back** --- commit verified changes, inspect Git
    history, or use the rollback workflow when needed.

## Project Structure

The repository contains separate backend and frontend components. The
following is a high-level guide; exact filenames may evolve as the
project develops.

``` text
CodePilot/
├── src/                  # FastAPI application, agent and backend modules
├── frontend/             # Streamlit dashboard
├── tests/                # Project tests
├── workspaces/           # Repository/task workspaces (runtime data)
├── sandbox/              # Test execution support
├── requirements.txt      # Backend Python dependencies
├── .env                  
└── README.md
```

Runtime folders and additional scripts may be present depending on the
current checkout.

## Prerequisites

-   Python installed on your machine.
-   Git installed and available on your `PATH`.
-   Docker Desktop installed and running (required for Docker-based
    verification).
-   A Google Gemini API key.
-   Access to the GitHub repositories you want to connect. Private
    repository cloning and pushing require suitable GitHub
    authentication and permissions.

## Local Setup

The commands below use the Windows PowerShell workflow used during
development.

### 1. Clone the CodePilot source repository

``` powershell
git clone <YOUR-CODEPILOT-REPOSITORY-URL>
cd <YOUR-CODEPILOT-FOLDER>
```

### 2. Create and activate the backend environment

``` powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a local `.env` file or set the environment variables required by
the current application configuration.

At minimum, provide the Gemini API key using the variable name expected
by the project code. The repository root can also be configured for
local testing:

``` powershell
$env:CODEPILOT_REPO_ROOT = "C:\path\to\your\test-repository"
```

Do not put API keys, access tokens, passwords, or other secrets in
source code or commit them to Git. Keep `.env` excluded through
`.gitignore`.

### 4. Start the FastAPI backend

From the CodePilot project root:

``` powershell
uvicorn src.api:app --reload
```

The local API is available at:

-   API: `http://127.0.0.1:8000`
-   Swagger UI: `http://127.0.0.1:8000/docs`

### 5. Start the Streamlit dashboard

Open a second PowerShell terminal:

``` powershell
cd frontend
```

If the frontend uses a separate virtual environment, activate it and
install the frontend dependencies from the dependency file maintained in
that folder. Then run:

``` powershell
streamlit run app.py
```

The dashboard is available at:

-   `http://localhost:8501`

> If your current checkout uses different startup commands, dependency
> files, or environment-variable names, follow the configuration in that
> checkout.

## Docker Verification

Docker Desktop must be running before starting a task that uses sandbox
verification.

CodePilot uses Docker to execute tests separately from the main
application environment. The Docker image and test-runner configuration
must be available to the backend. Review the project's Docker-related
configuration before changing image names, mounts, permissions, or
execution settings.

**Security note:** Running repository code and tests is potentially
dangerous. Only connect repositories you trust. Keep the Docker sandbox
isolated, avoid exposing the Docker daemon to the public internet, and
do not run the service with unrestricted access to host files or
credentials.

## GitHub Authentication

Some local workflows can operate on an already available local
repository without GitHub credentials. Operations involving private
repository cloning or pushing to GitHub require valid authentication and
the appropriate repository permissions.

For a public demonstration, use a dedicated repository containing
code and no secrets. Do not expose personal access tokens or
other credentials in the frontend, logs, screenshots, or repository.

## Configuration and Data

-   Keep API keys and tokens in environment variables or an appropriate
    secrets manager.
-   Back up SQLite data if task history needs to be retained.
-   Preserve workspace storage if active tasks or repository clones need
    to survive restarts.
-   Before redeployment or cleanup, make sure persistent data and
    workspaces are not accidentally deleted.

## Current Limitations and Deployment Notes

-   A complete deployment needs a host that supports the backend,
    Streamlit, Docker-based test execution, and persistent storage.
-   A platform that can host a Docker image does not necessarily allow
    the running application to launch additional Docker containers.
-   Free hosting plans may have sleeping services, ephemeral
    filesystems, memory limits, or restrictions on Docker access.
-   A temporary tunnel to a locally running application is only
    available while the host machine and application processes remain
    online.
-   GitHub push functionality requires server-side authentication when
    running in the cloud; credentials configured on a developer's laptop
    are not automatically available to a remote server.

## Roadmap

Potential future improvements include:

-   GitHub OAuth or securely managed per-user GitHub credentials.
-   More robust multi-user authentication and repository isolation.
-   Production deployment with persistent storage and hardened sandbox
    execution.
-   Automated deployment pipeline.
-   Expanded test coverage, observability, and audit logging.

## Contributing

Contributions and suggestions are welcome. For changes to the agent
workflow, repository operations, or sandbox execution, include tests
where practical and document any new configuration requirements.

## Security

Please do not submit real secrets, private keys, access tokens, or
sensitive repository contents in issues or demo repositories. Treat
generated patches and repository test execution as untrusted until
reviewed and verified.

------------------------------------------------------------------------

**CodePilot** --- inspect, propose, review, verify, and manage code
changes with a human in control.
