import smtplib
from email.utils import formataddr
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from django.conf import settings  # ✅ import Django settings


def send_email(name, dest, link):
    """Send an emergency alert email using Gmail SMTP."""

    try:
        # ✅ Connect to Gmail SMTP server
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()

        # ✅ Login using credentials from settings.py
        server.login(settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD)

        # ✅ Load and format HTML email template
        with open("main_app/templates/main_app/email.html") as email_html:
            email_body = email_html.read().format(name=name, link=link)

        msg = MIMEMultipart()
        msg["Subject"] = "🚨 EMERGENCY ALERT!"
        msg["From"] = formataddr(("TEAM RESCUE", settings.EMAIL_HOST_USER))
        msg["To"] = dest
        msg.attach(MIMEText(email_body, "html"))

        # ✅ Send the email
        server.sendmail(settings.EMAIL_HOST_USER, dest, msg.as_string())
        server.quit()

        print(f"✅ Emergency email sent successfully to {dest}")

    except Exception as e:
        print(f"❌ Error while sending email: {e}")
