"""Sign in to Databricks: as yourself locally, or as the service principal in CI.

`python -m ingestion.databricks_auth` prints a one-hour access token for dbt, whose
own service principal sign-in always asks for every scope and cannot be limited.
"""

import os

# What the service principal's secret allows. Asking for more is refused or pointless.
CI_SCOPES = ["sql", "files"]


def client():
    from databricks.sdk import WorkspaceClient

    if os.environ.get("DATABRICKS_CLIENT_SECRET"):
        return WorkspaceClient(auth_type="oauth-m2m", scopes=CI_SCOPES)
    return WorkspaceClient()


if __name__ == "__main__":
    print(client().config.authenticate()["Authorization"].removeprefix("Bearer "))
