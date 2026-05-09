import os
import shutil
import textwrap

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


def pick(value, *keys, default=None):
    if not isinstance(value, dict):
        return default

    for key in keys:
        if key in value and value[key]:
            return value[key]

    return default


def header_value(email, name):
    headers = pick(email, "headers", default=[]) or pick(
        pick(email, "payload", default={}),
        "headers",
        default=[],
    )

    for header in headers:
        if str(header.get("name", "")).lower() == name.lower():
            return header.get("value")

    return None


def find_email_list(value):
    value = as_jsonable(value)

    if isinstance(value, list):
        return value

    if not isinstance(value, dict):
        return []

    for key in ("emails", "messages", "mails", "items", "data", "result"):
        nested = value.get(key)
        if isinstance(nested, list):
            return nested
        if isinstance(nested, dict):
            found = find_email_list(nested)
            if found:
                return found

    return []


def format_email(email, index, width):
    subject = pick(email, "subject", "Subject") or header_value(email, "Subject")
    sender = pick(email, "from", "sender", "From") or header_value(email, "From")
    date = pick(email, "date", "Date") or header_value(email, "Date")
    snippet = pick(email, "snippet", "preview", "body", "text", default="")

    subject = subject or "(no subject)"
    sender = sender or "Unknown sender"
    date = date or "Unknown date"

    body_width = max(40, width - 4)
    snippet = " ".join(str(snippet).split())
    wrapped_snippet = textwrap.fill(
        snippet or "(no preview available)",
        width=body_width,
        initial_indent="    ",
        subsequent_indent="    ",
    )

    return "\n".join(
        [
            f"{index}. {subject}",
            f"   From: {sender}",
            f"   Date: {date}",
            wrapped_snippet,
        ]
    )


def print_emails(emails_response):
    emails = find_email_list(emails_response)
    width = shutil.get_terminal_size(fallback=(88, 24)).columns
    divider = "-" * min(width, 88)

    if not emails:
        print("No read emails found.")
        return

    print(f"\nLast {len(emails)} read Gmail emails")
    print(divider)

    for index, email in enumerate(emails, start=1):
        print(format_email(email, index, width))
        if index != len(emails):
            print(divider)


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
    print_emails(emails)
