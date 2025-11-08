import sys, threading, os, csv
from PySide6.QtCore import Qt, Signal, QObject
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTextEdit,
    QPushButton,
    QFileDialog,
    QProgressBar,
    QMessageBox,
    QFormLayout,
    QGroupBox,
    QSizePolicy,
)

from . import email_core as core
from . import ui_theme


class Signals(QObject):
    log = Signal(str)
    done = Signal()
    progress = Signal(int, int, int)


class Main(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Email Automation (Desktop)")
        self.resize(900, 800)

        self._last_sent = 0
        self._last_failed = 0
        self._total = 0

        self.brand_name = "UI Email Automation"
        self.logo_path = "assets/logo.png"

        # --------- Create ALL widgets here ---------
        # Main fields
        self.csv_path = QLineEdit()
        self.csv_path.setPlaceholderText("No CSV")
        self.csv_path.setReadOnly(True)

        self.btn_browse_csv = QPushButton("Choose CSV…")
        self.btn_browse_csv.setObjectName("orange")

        self.subject_field = QLineEdit()
        self.subject_field.setPlaceholderText("Write subject...")
        self.text_body = QTextEdit()
        self.text_body.setPlaceholderText("Write the message here.")

        self.err_subj = self._mk_error_label()
        self.err_body = self._mk_error_label()
        self.err_csv = self._mk_error_label()

        # Attach file (optional)
        self.attach_path = QLineEdit()
        self.attach_path.setPlaceholderText("No attachment")
        self.attach_path.setReadOnly(True)

        self.btn_browse_attach = QPushButton("Attach file")
        self.btn_browse_attach.setObjectName("orange")

        # Buttons
        self.btn_send_test = QPushButton("Send test")
        self.btn_send_test.setObjectName("success")
        self.btn_start_campaign = QPushButton("Start sending")
        self.btn_start_campaign.setObjectName("primary")
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("danger")
        self.btn_stop.setEnabled(False)

        # Log and progress
        self.progress = QProgressBar()
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)

        # Status bar
        self.status_label = QLabel("Sent: 0/0   |   Failed: 0   |   Remaining: 0")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )

        # --------- Style and Layout ---------
        self._make_layout()

        # --------- Signals ---------
        self.btn_browse_csv.clicked.connect(self.pick_csv)
        self.btn_browse_attach.clicked.connect(self.pick_attach)
        self.btn_send_test.clicked.connect(self.send_test)
        self.btn_start_campaign.clicked.connect(self.start_campaign)
        self.btn_stop.clicked.connect(self.stop_campaign)

        self._csv_valid = False
        self.subject_field.textChanged.connect(
            lambda: self._on_field_edited(self.subject_field)
        )
        self.text_body.textChanged.connect(
            lambda: self._on_field_edited(self.text_body)
        )

        # worker/signals
        self.sig = Signals()
        self.sig.log.connect(self._log)
        self.sig.done.connect(self._done)
        self.sig.progress.connect(self._on_progress)
        self._stop = threading.Event()
        self.worker = None

    # ---------- UI helpers ----------

    def _make_layout(self):
        root = QVBoxLayout(self)

        # --- Header ---
        hdr = QLabel(self.brand_name)
        hdr.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        hdr.setStyleSheet("font-weight:700; font-size:16px; margin:6px 0;")
        root.addWidget(hdr)

        # --- Message ---
        form = QFormLayout()
        csv_row_widget = QWidget()
        csv_row = QHBoxLayout(csv_row_widget)
        csv_row.setContentsMargins(0, 0, 0, 0)
        csv_row.setSpacing(6)
        csv_row.addWidget(self.csv_path)
        csv_row.addWidget(self.btn_browse_csv)

        csv_box = QWidget()
        csv_box_v = QVBoxLayout(csv_box)
        csv_box_v.setContentsMargins(0, 0, 0, 0)
        csv_box_v.setSpacing(2)
        csv_box_v.addWidget(csv_row_widget)
        csv_box_v.addWidget(self.err_csv)

        form.addRow("Recipients (CSV)", csv_box)

        # Subject: field + error
        subj_box = QWidget()
        subj_v = QVBoxLayout(subj_box)
        subj_v.setContentsMargins(0, 0, 0, 0)
        subj_v.setSpacing(2)
        subj_v.addWidget(self.subject_field)
        subj_v.addWidget(self.err_subj)
        form.addRow("Subject", subj_box)

        # Body: field + error
        body_box = QWidget()
        body_v = QVBoxLayout(body_box)
        body_v.setContentsMargins(0, 0, 0, 0)
        body_v.setSpacing(2)
        body_v.addWidget(self.text_body)
        body_v.addWidget(self.err_body)
        form.addRow("Message (text)", body_box)
        attach_row = QHBoxLayout()
        attach_row.addWidget(self.attach_path)
        attach_row.addWidget(self.btn_browse_attach)
        form.addRow("Attach file", attach_row)

        box_msg = QGroupBox("E-mail")
        box_msg.setLayout(form)
        root.addWidget(box_msg)

        # --- Controls ---
        box_ctrl = QGroupBox("Sending")
        h = QHBoxLayout()
        h.addWidget(self.btn_send_test)
        h.addWidget(self.btn_start_campaign)
        h.addWidget(self.btn_stop)
        box_ctrl.setLayout(h)
        root.addWidget(box_ctrl)

        # --- Progress + Log ---
        root.addWidget(self.progress)
        root.addWidget(self.status_label)
        box_log = QGroupBox("Log")
        v = QVBoxLayout()
        v.addWidget(self.log_box)
        box_log.setLayout(v)
        root.addWidget(box_log)

        self.setLayout(root)

    def _render_with_row(self, subj_tpl: str, text_tpl: str, row: dict):
        data = {k: (v if v is not None else "") for k, v in row.items()}
        missing = self._find_placeholders(subj_tpl) | self._find_placeholders(text_tpl)
        missing -= set(data.keys())

        class _SafeDict(dict):
            def __missing__(self, key):
                return "{" + key + "}"

        def safe_format(tpl: str) -> str:
            try:
                return (tpl or "").format_map(_SafeDict(data))
            except Exception:
                return tpl or ""

        subject = safe_format(subj_tpl)
        text = safe_format(text_tpl)
        return subject, text, missing

    def _confirm_send(self, total: int) -> bool:
        resp = QMessageBox.question(
            self,
            "Confirm sending",
            f"Are you sure you want to send {total} emails to {total} recipients?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return resp == QMessageBox.StandardButton.Yes

    def _first_valid_row(self, path: str) -> dict:
        if not os.path.exists(path):
            return {}
        try:
            with open(path, newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    e = (row.get("email") or "").strip()
                    if e:
                        return row
        except Exception:
            pass
        return {}

    def _find_placeholders(self, tpl: str) -> set:
        import re

        return set(re.findall(r"{([a-zA-Z0-9_]+)}", tpl or ""))

        import html as _html

        return _html.escape(s or "")

    def _count_recipients(self, path: str, *, dedupe: bool = True) -> int:
        if not os.path.exists(path):
            return 0
        try:
            seen = set()
            cnt = 0
            with open(path, newline="", encoding="utf-8") as f:
                r = csv.DictReader(f)
                headers = [h.strip().lower() for h in (r.fieldnames or [])]
                if "email" not in headers:
                    return 0
                for row in r:
                    e = (row.get("email") or "").strip()
                    if not e:
                        continue
                    if dedupe:
                        k = e.lower()
                        if k in seen:
                            continue
                        seen.add(k)
                    cnt += 1
            return cnt
        except Exception:
            return 0

    def _set_total(self, total: int):
        self._total = max(0, total)
        self._last_sent = 0
        self._last_failed = 0
        self.progress.setMaximum(self._total if self._total > 0 else 1)
        self.progress.setValue(0)
        remaining = self._total
        self.status_label.setText(
            f"Sent: 0/{self._total} | Failed: 0 | Remaining: {remaining}"
        )

    # ---------- Slots ----------
    def _on_progress(self, sent: int, failed: int, total: int):
        self._last_sent, self._last_failed, self._total = sent, failed, total
        remaining = max(0, total - sent - failed)
        self.progress.setMaximum(total if total > 0 else 1)
        self.progress.setValue(sent + failed)
        self.status_label.setText(
            f"Sent: {sent}/{total} | Failed: {failed} | Remaining: {remaining}"
        )

    def _mk_error_label(self):
        lab = QLabel()
        lab.setProperty("role", "error")
        lab.setVisible(False)
        lab.setWordWrap(True)
        return lab

    def _set_error(self, label: QLabel, text: str):
        label.setText(text or "")
        label.setVisible(bool(text))

    def _set_busy(self, busy: bool):
        lock = [
            self.btn_browse_csv,
            self.btn_browse_attach,
            self.subject_field,
            self.text_body,
            self.csv_path,
            self.attach_path,
            self.btn_send_test,
            self.btn_start_campaign,
        ]
        for w in lock:
            w.setEnabled(not busy)

        self.btn_stop.setEnabled(busy)

    def _reset_form(self):
        # input fields
        self.csv_path.clear()
        self.attach_path.clear()
        self.subject_field.clear()
        self.text_body.clear()

        self._set_total(0)

        # markup/validation and buttons
        self._csv_valid = False
        self._mark_invalid(self.subject_field, False)
        self._mark_invalid(self.text_body, False)
        self._mark_invalid(self.csv_path, False)
        self._update_actions_enabled()

        self._set_error(self.err_subj, "")
        self._set_error(self.err_body, "")
        self._set_error(self.err_csv, "")

        # progress bar and status
        self.progress.setMaximum(1)
        self.progress.setValue(0)
        self.status_label.setText("Sent: 0/0   |   Failed: 0   |   Remaining: 0")

        # optional: clear ATTACHMENT_OVERRIDE
        core.ATTACHMENT_OVERRIDE = None

    def _mark_invalid(self, w, invalid: bool):
        w.setProperty("invalid", invalid)
        # re-polish to refresh the style immediately
        w.style().unpolish(w)
        w.style().polish(w)
        w.update()

    def _on_field_edited(self, w):
        self._mark_invalid(w, False)
        if w is self.subject_field:
            self._set_error(self.err_subj, "")
        if w is self.text_body:
            self._set_error(self.err_body, "")

    def _validate_inputs(self, show_errors: bool = True, markErrors=True) -> bool:
        subj_ok = bool(self.subject_field.text().strip())
        body_ok = bool(self.text_body.toPlainText().strip())
        path = self.csv_path.text().strip()
        csv_ok = self._check_csv_file(path)
        self._csv_valid = csv_ok

        ok = subj_ok and body_ok and csv_ok

        if show_errors and not ok:
            self._mark_invalid(self.subject_field, not subj_ok)
            self._mark_invalid(self.text_body, not body_ok)
            self._mark_invalid(self.csv_path, not csv_ok)

            self._set_error(self.err_subj, "" if subj_ok else "Fill in a Subject.")
            self._set_error(self.err_body, "" if body_ok else "Fill in the message")
            self._set_error(
                self.err_csv,
                (
                    ""
                    if csv_ok
                    else "Please select a valid CSV with an 'email' column and at least one row."
                ),
            )

            if not subj_ok:
                self.subject_field.setFocus()
            elif not body_ok:
                self.text_body.setFocus()
            else:
                self.btn_browse_csv.setFocus()

        return ok

    def pick_csv(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose CSV", "data", "CSV Files (*.csv);;All Files (*)"
        )
        if path:
            self.csv_path.setText(path)
            self._csv_valid = self._check_csv_file(path)

            # clean up visual errors
            self._mark_invalid(self.csv_path, False)
            self._set_error(self.err_csv, "")

            # new: count valid emails and show in status bar
            total = self._count_recipients(path) if self._csv_valid else 0
            self._set_total(total)

            self._update_actions_enabled()

    def _check_csv_file(self, path: str) -> bool:
        if not os.path.exists(path):
            return False
        try:
            with open(path, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                headers = [h.strip().lower() for h in (reader.fieldnames or [])]
                if "email" not in headers:
                    return False
                for row in reader:
                    if (row.get("email") or "").strip():
                        return True
            return False
        except Exception:
            return False

    def _update_actions_enabled(self):
        self.btn_send_test.setEnabled(True)
        self.btn_start_campaign.setEnabled(self.worker is None)

    def pick_attach(self):
        path, _ = QFileDialog.getOpenFileName(self, "Attach file", "", "All files (*)")
        if path:
            self.attach_path.setText(path)

    def _log(self, text: str):
        self.log_box.append(text)

    def _done(self):
        self.btn_start_campaign.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.worker = None
        self._set_busy(False)
        self._log("Campaign ended.")

        # we clear the form only if the submission has gone through the entire list
        if self._total and (self._last_sent + self._last_failed) >= self._total:
            self._reset_form()

    # ---------- Actions ----------
    def send_test(self):
        if not self._validate_inputs(show_errors=True):
            return

        row = self._first_valid_row(self.csv_path.text().strip()) or {}
        subject_tpl = self.subject_field.text()
        text_tpl = self.text_body.toPlainText()

        subject, text_body, missing = self._render_with_row(subject_tpl, text_tpl, row)

        self._log(f"[DRY RUN] To: {row.get('email','—')}")
        self._log(f"[DRY RUN] Subject: {subject or '—'}")
        self._log("[DRY RUN] Body:\n" + (text_body or "—"))
        if missing:
            self._log("[DRY RUN] Missing placeholders: " + ", ".join(sorted(missing)))

    def start_campaign(self):
        if not self._validate_inputs(show_errors=True, markErrors=True):
            return

        csv_path = self.csv_path.text().strip()
        total = self._count_recipients(csv_path)
        self._set_total(total)

        self._stop.clear()
        self.progress.setValue(0)
        core.ATTACHMENT_OVERRIDE = self.attach_path.text().strip() or None

        if not self._confirm_send(total):
            self._log("Sending canceled by user.")
            return

        self._set_busy(True)
        subject_tpl = self.subject_field.text()

        text_path = core.TEXT_TMPL_PATH

        def run():
            def thread_log(msg: str):
                self.sig.log.emit(msg)

            try:
                core.run_campaign(
                    csv_path,
                    subject_tpl,
                    text_path,
                    log_cb=thread_log,
                    stop_flag=self._stop.is_set,
                    progress_cb=lambda s, f, t: self.sig.progress.emit(s, f, t),
                )
            except Exception as e:
                self.sig.log.emit(f"[ERR] {e}")
            finally:
                self.sig.done.emit()

        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()
        self._log("Sending started...")

    def stop_campaign(self):
        self._stop.set()
        self.btn_stop.setEnabled(False)
        self._log("Stop requested..")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    ui_theme.apply_theme(app)
    w = Main()
    w.show()
    sys.exit(app.exec())
