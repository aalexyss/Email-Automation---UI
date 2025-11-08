# app/core/email_core.py
from datetime import datetime
from pathlib import Path
from string import Template
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from typing import Callable, Optional
from email_validator import validate_email, EmailNotValidError
from dotenv import load_dotenv
import smtplib, socket, csv, mimetypes, os, random, time, ssl, re


# --- load config.env from the project root
ROOT_DIR = Path(__file__).resolve().parent.parent  # app/ -> project root
ENV_PATH = ROOT_DIR / "config.env"
load_dotenv(dotenv_path=ENV_PATH, override=True)

# All your existing settings – same keys:
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_SECURE = os.getenv("SMTP_SECURE", "starttls").lower()  # starttls | ssl | none
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")

FROM_NAME = os.getenv("FROM_NAME", "")
FROM_EMAIL = os.getenv("FROM_EMAIL", SMTP_USER)
REPLY_TO = os.getenv("REPLY_TO", FROM_EMAIL)

SUBJECT_TMPL = os.getenv("SUBJECT", "Hello ${name}")
ATTACHMENT_PATH = os.getenv("ATTACHMENT_PATH", "").strip() or None

RATE_LIMIT_PER_MIN = max(1, int(os.getenv("RATE_LIMIT_PER_MIN", "60")))
MAX_RETRIES = max(1, int(os.getenv("MAX_RETRIES", "3")))
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"

UNSUBSCRIBE_MAILTO = os.getenv("UNSUBSCRIBE_MAILTO", "")
UNSUBSCRIBE_URL = os.getenv("UNSUBSCRIBE_URL", "")

HTML_TMPL_PATH = os.getenv(
    "HTML_TMPL_PATH", os.path.join("data", "email_template.html")
)
TEXT_TMPL_PATH = os.getenv("TEXT_TMPL_PATH", os.path.join("data", "email_template.txt"))
RECIPIENTS_CSV = os.getenv("RECIPIENTS_CSV", os.path.join("data", "recipients.csv"))
SUPPRESSIONS_FILE = os.getenv(
    "SUPPRESSIONS_FILE", os.path.join("data", "suppressions.txt")
)

FALLBACKS = {"name": "there", "company": ""}
JITTER = 0.2

ATTACHMENT_OVERRIDE = None


# ------ your original helper functions (with minimal changes to where the paths are) ------
def read_template(path: str) -> Template:
    with open(path, "r", encoding="utf-8") as f:
        return Template(f.read())


def extract_placeholders(*tmpls: Template) -> set[str]:
    pat = re.compile(r"\$\{([a-zA-Z_]\w*)\}")
    keys = set()
    for t in tmpls:
        s = t.template if isinstance(t, Template) else str(t)
        keys.update(pat.findall(s))
    return keys


def ensure_required_fields(row: dict, used_keys: set[str]):
    required = {"email"} | (used_keys & {"name", "company"})
    for key in required - {"email"}:
        val = (row.get(key) or "").strip()
        if not val:
            fb = FALLBACKS.get(key, None)
            if fb is None:
                return False, f"Missing required field '{key}'."
            row[key] = fb
    return True, ""


def load_recipients(csv_path: str):
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            out = {}
            for k, v in row.items():
                if k is None:
                    continue
                key = k.strip().lower()
                out[key] = (v or "").strip()
            if any(out.values()):
                yield out


def attach_file(msg: EmailMessage, file_path: str):
    import mimetypes, os

    ctype, encoding = mimetypes.guess_type(file_path)
    if ctype is None or encoding is not None:
        ctype = "application/octet-stream"
    maintype, subtype = ctype.split("/", 1)
    with open(file_path, "rb") as f:
        data = f.read()
    msg.add_attachment(
        data, maintype=maintype, subtype=subtype, filename=os.path.basename(file_path)
    )


def normalize_email(addr: str) -> str | None:
    try:
        v = validate_email(addr, check_deliverability=True)
        return v.normalized
    except EmailNotValidError:
        return None


def csv_preflight(csv_path: str, required=("email",)) -> bool:
    try:
        with open(csv_path, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            headers = next(reader, None)
    except FileNotFoundError:
        return False
    if not headers:
        return False
    norm = [(h or "").strip().lower() for h in headers]
    missing = [c for c in required if c not in norm]
    return not missing


def smtp_client():
    ctx = ssl.create_default_context()
    if SMTP_SECURE == "ssl":
        server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=ctx, timeout=30)
        server.ehlo()
    else:
        server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30)
        server.ehlo()
        if SMTP_SECURE == "starttls":
            server.starttls(context=ctx)
            server.ehlo()
        elif SMTP_SECURE == "none":
            pass
    server.login(SMTP_USER, SMTP_PASS)
    return server


def build_message(
    row: dict, subject_tmpl: Template, text_tmpl: Template
) -> EmailMessage:
    substitutions = dict(row)
    msg = EmailMessage()
    msg["Subject"] = subject_tmpl.safe_substitute(substitutions)
    msg["From"] = formataddr((FROM_NAME, FROM_EMAIL))
    msg["Reply-To"] = REPLY_TO
    msg["Message-ID"] = make_msgid()
    msg["Date"] = formatdate(localtime=True)
    msg["To"] = formataddr((row.get("name", ""), row["email"]))

    lh = []
    if UNSUBSCRIBE_MAILTO:
        lh.append(f"<mailto:{UNSUBSCRIBE_MAILTO}>")
    if UNSUBSCRIBE_URL:
        lh.append(f"<{Template(UNSUBSCRIBE_URL).safe_substitute(substitutions)}>")
    if lh:
        msg["List-Unsubscribe"] = ", ".join(lh)
        msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"

    if ATTACHMENT_PATH:
        attach_path = ATTACHMENT_OVERRIDE or ATTACHMENT_PATH
        if attach_path:
            try:
                attach_file(msg, attach_path)
            except Exception:
                pass

    return msg


# ---- API that the UI will call ----
def send_test_email(to: str, subject: str, text: str, html: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((FROM_NAME, FROM_EMAIL))
    msg["To"] = to
    msg["Date"] = formatdate(localtime=True)
    if html and text:
        msg.set_content(text)
        msg.add_alternative(html, subtype="html")
    elif html:
        import re

        msg.set_content(re.sub("<[^<]+?>", "", html))
        msg.add_alternative(html, subtype="html")
    else:
        msg.set_content(text or "")
    with smtp_client() as smtp:
        smtp.send_message(msg)


def run_campaign(
    csv_path: str,
    subject_tpl: str,
    text_tpl: str,
    log_cb,
    stop_flag,
    progress_cb: Optional[Callable[[int, int, int], None]] = None,
):
    # log_cb(str), stop_flag() -> bool
    subject_tmpl = Template(subject_tpl)
    text_tmpl = read_template(text_tpl)
    used_keys = extract_placeholders(subject_tmpl, text_tmpl)

    if not csv_preflight(
        csv_path, required=tuple({"email"} | (used_keys & {"name", "company"}))
    ):
        log_cb("CSV is missing columns or is empty.")
        return

    rows = list(load_recipients(csv_path))
    total = len(rows)
    log_cb(f"Loaded recipients: {total}")
    if progress_cb:
        progress_cb(0, 0, total)

    if total == 0:
        return

    with smtp_client() as smtp:
        sent = failed = 0
        for i, row in enumerate(rows, start=1):
            if stop_flag():
                log_cb("User-initiated termination.")
                break

            email = (row.get("email") or "").strip()
            normalized = normalize_email(email)
            if not normalized:
                failed += 1
                log_cb(f"[{i}/{total}] Invalid: {email}")
                continue
            row["email"] = normalized

            ok, reason = ensure_required_fields(row, used_keys)
            if not ok:
                failed += 1
                log_cb(f"[{i}/{total}] {reason}")
                continue

            msg = build_message(row, subject_tmpl, text_tmpl)

            delivered = False
            for attempt in range(1, MAX_RETRIES + 1):
                try:
                    if DRY_RUN:
                        if log_cb:
                            log_cb(f"[{i}/{total}] DRY-RUN → {row['email']}")
                        delivered = True
                        break
                    smtp.send_message(msg)
                    delivered = True
                    if log_cb:
                        log_cb(f"[{i}/{total}] OK → {row['email']}")
                    break
                except smtplib.SMTPResponseException as e:
                    code = e.smtp_code
                    is_temp = 400 <= code < 500
                    log_cb(f"[{i}/{total}] SMTP {code} → {email}: {e.smtp_error}")
                except Exception as e:
                    is_temp = True
                    log_cb(f"[{i}/{total}] Error → {email}: {e}")
                # backoff
                if attempt < MAX_RETRIES and is_temp:
                    wait = min(60, (2 ** (attempt - 1)) + random.uniform(0, 0.2))
                    time.sleep(wait)
                else:
                    failed += 1
                    break

            if delivered:
                sent += 1
            else:
                failed += 1

            if progress_cb:
                progress_cb(sent, failed, total)

    log_cb(f"Ready. Sent: {sent} | Failed: {failed}")
