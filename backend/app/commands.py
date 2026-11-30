"""Operational checks that never expose mail credentials or send test messages."""
import smtplib
import ssl
from urllib.error import HTTPError, URLError

import click

from app.utils.password_reset import check_brevo_email_access, mail_connection, missing_email_settings, send_test_email


def register_commands(app):
    @app.cli.command("check-email")
    @click.option("--send-test", is_flag=True, help="Send a harmless test email to the configured sender address.")
    def check_email(send_test):
        """Check email access; optionally verify sending to your own address."""
        missing = missing_email_settings(app.config)
        if missing:
            raise click.ClickException("Set these values in backend/.env: " + ", ".join(missing))
        if app.config.get("BREVO_API_KEY"):
            try:
                if send_test:
                    with app.app_context():
                        send_test_email()
                else:
                    check_brevo_email_access(app.config)
            except HTTPError as error:
                if error.code == 401:
                    raise click.ClickException("Brevo rejected the API key (HTTP 401). Check that you used an API key, not an SMTP key.") from None
                if error.code == 403:
                    raise click.ClickException("Brevo denied transactional-email access (HTTP 403). Check that this API key has Transactional email: All permission, that your IP is allowed, and that transactional sending is active.") from None
                if error.code == 400:
                    raise click.ClickException("Brevo rejected the email (HTTP 400). Check that BREVO_SENDER_EMAIL exactly matches a verified sender in Brevo.") from None
                raise click.ClickException(f"Brevo rejected the API request (HTTP {error.code}). Check your account settings and Brevo transactional logs.") from None
            except (URLError, OSError):
                raise click.ClickException("Could not connect to Brevo. Check network access and try again.") from None
            if send_test:
                click.echo("Brevo accepted the test email. Check the sender's inbox and Brevo transactional logs for delivery.")
            else:
                click.echo("Brevo transactional-email read access verified. No email was sent; verify sending with --send-test.")
            return
        try:
            if send_test:
                with app.app_context():
                    send_test_email()
                click.echo("Test email sent. Check the sender's inbox.")
                return
            with mail_connection(app.config) as smtp:
                code, _ = smtp.noop()
                if code != 250:
                    raise click.ClickException("The email server is not ready. Try again later.")
        except smtplib.SMTPAuthenticationError:
            raise click.ClickException("Gmail rejected the credentials. Check your full Gmail address and Google app password.") from None
        except ssl.SSLError:
            raise click.ClickException("The email server's TLS certificate could not be verified.") from None
        except (OSError, smtplib.SMTPException):
            raise click.ClickException("Could not connect to the email server. Check the host, port and network access.") from None
        click.echo("Email connection and authentication verified. No email was sent.")
