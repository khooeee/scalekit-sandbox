import json
import os

import scalekit.client
from dotenv import load_dotenv

load_dotenv()

CONNECTION_NAME = "gmail"
IDENTIFIER = os.getenv("APP_USER_ID", "user_123")

scalekit = scalekit.client.ScalekitClient(
    client_id=os.environ["SCALEKIT_CLIENT_ID"],
    client_secret=os.environ["SCALEKIT_CLIENT_SECRET"],
    env_url=os.environ["SCALEKIT_ENV_URL"],
)

actions = scalekit.actions


def as_jsonable(value):
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if hasattr(value, "dict"):
        return value.dict()
    if isinstance(value, (dict, list, str, int, float, bool)) or value is None:
        return value
    return getattr(value, "__dict__", str(value))


def ensure_gmail_connected():
    response = actions.get_or_create_connected_account(
        connection_name=CONNECTION_NAME,
        identifier=IDENTIFIER,
    )

    account = response.connected_account

    if account.status != "ACTIVE":
        auth = actions.get_authorization_link(
            connection_name=CONNECTION_NAME,
            identifier=IDENTIFIER,
        )

        print("Authorize Gmail here:")
        print(auth.link)
        input("\nPress Enter after the user finishes authorization...")

    # Re-fetch before tool execution so Scalekit can return the latest auth state.
    response = actions.get_connected_account(
        connection_name=CONNECTION_NAME,
        identifier=IDENTIFIER,
    )

    account = response.connected_account
    if account.status != "ACTIVE":
        raise RuntimeError(f"Gmail account is not active yet. Status: {account.status}")

    return account


def fetch_last_3_read_emails():
    ensure_gmail_connected()

    return actions.execute_tool(
        tool_name="gmail_fetch_mails",
        identifier=IDENTIFIER,
        tool_input={
            "query": "is:read",
            "max_results": 3,
            "format": "metadata",
            "include_spam_trash": False,
        },
    )


if __name__ == "__main__":
    emails = fetch_last_3_read_emails()
    print(json.dumps(as_jsonable(emails), indent=2))
