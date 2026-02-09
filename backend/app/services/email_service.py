import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SmtpConfig:
    host: str
    port: int
    user: str
    password: str

    @classmethod
    def from_env(cls) -> "SmtpConfig":
        import os

        host = os.getenv("SMTP_HOST")
        port = os.getenv("SMTP_PORT")
        user = os.getenv("SMTP_USER")
        password = os.getenv("SMTP_PASSWORD")
        if not host or not port or not user or not password:
            raise RuntimeError("Missing required SMTP environment variables")
        return cls(host=host, port=int(port), user=user, password=password)


class EmailService:
    def __init__(self, config: SmtpConfig) -> None:
        self._config = config

    def send_temp_password(self, to_email: str, temp_password: str) -> None:
        message = EmailMessage()
        message["Subject"] = "Temporary password reset"
        message["From"] = self._config.user
        message["To"] = to_email
        message.set_content(
            "Your password has been reset.\n\n"
            f"Temporary password: {temp_password}\n"
            "Please sign in and change it immediately."
        )

        try:
            with smtplib.SMTP(self._config.host, self._config.port) as server:
                server.starttls()
                server.login(self._config.user, self._config.password)
                server.send_message(message)
        except smtplib.SMTPException as exc:
            logger.error("Failed to send password reset email: %s", exc)
            raise
