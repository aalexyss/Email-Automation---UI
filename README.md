UI Email Automation

A lightweight desktop tool for sending personalized text emails via SMTP. You import a CSV with columns email, name, company, write a subject and message (supports placeholders like {name} and {company}), optionally add an attachment for all, and send. The application validates addresses, shows live progress and a detailed log (OK / Invalid / Error), makes automatic retries on temporary errors, and has a safe DRY RUN mode that allows previewing without actually sending. Works locally—credentials remain in config.env, outside the repo. Suitable for quick campaigns, internal messages, and small to medium-volume outreach without complications.


Features:
    - Simple UI: CSV → Subject → Message → Send.
    - Placeholders in subject and text: {name}, {company}.
    - Optional attachment (same for all).
    - Sending log and counter (Sent / Failed).
    - DRY_RUN mode for safe testing (without real sending).

Requirements:
    - Python 3.10+
    - Working SMTP (Gmail/Outlook/other).
    - For Gmail with 2FA – use App Password.

Quick Start
# 1) Log in to the project root
    -cd path/to/project

# 2) Virtual Environment
    -python3 -m venv venv
    -source venv/bin/activate # Windows: venv\Scripts\activate

# 3) Dependencies
    -pip install -r requirements.txt

# 4) Config (see below) – fill in config.env

# 5) Start UI
    -python3 -m app.desktop_email

Configuration (config.env):
    - Example (don't commit it publicly):

    SMTP_HOST=smtp.gmail.com
    SMTP_PORT=587
    SMTP_SECURE=starttls # starttls|ssl|none
    SMTP_USER=you@example.com
    SMTP_PASS=your_password

    FROM_NAME=Your Name
    FROM_EMAIL=you@example.com
    REPLY_TO=you@example.com

    SUBJECT=Hi ${name}, quick note from ${company}
    MAX_RETRIES=3
    ATTACHMENT_PATH=
    DRY_RUN=false

Notes:
    - SUBJECT here is with ${name}/${company} (Template syntax). In the UI you can also write {name}/{company} – the code accepts them.
    - Leave ATTACHMENT_PATH empty if there is no attachment.
    - For testing – set DRY_RUN=true, for real sending false.

CSV format:
    - At least one column email. Optionally name, company.
    - data/recipients.csv (example):
        email,name,company
        alice@example.com,Alice,Acme Inc
        bob@example.com,Bob,Globex

Usage (UI):
    1) "Choose CSV..." → select recipients.csv.
    2) Fill in Subject and Message (text).
    3) Supported placeholders: {name}, {company}.
    4) Optional: "Attach file".
    5) "Send test" (does a DRY-view in the logs, doesn't send anything).
    6) "Start sending" → confirm → send.

Placeholders:
    In the Subject and Message, you can use {name} and {company}.

    Example:
        Subject: Hi {name}, quick note from {company}
    Message:
        Hello {name},

        I'm reaching out from {company}.

    - If a value is missing in the CSV, defaults are used: name="there", company="".

How sending works:
    Each message is plain text.
    The attachment (if specified) is added to each email.
    Retries: up to MAX_RETRIES with backoff on temporary errors.
    The log at the bottom shows the progress: OK, Invalid, Error, and final report.
