"""Deliver password-reset links through a configured TLS SMTP server."""
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import urlencode, urlsplit, urlunsplit


def reset_email_settings(config):
    host = config.get('SMTP_HOST', '')
    sender = config.get('SMTP_FROM', '')
    public_url = config.get('PASSWORD_RESET_URL', '')
    username = config.get('SMTP_USERNAME', '')
    password = config.get('SMTP_PASSWORD', '')
    if not all((host, sender, public_url)) or bool(username) != bool(password):
        raise ValueError('Incomplete password reset email settings')
    security = config.get('SMTP_SECURITY') or 'starttls'
    if security not in ('starttls', 'ssl'):
        raise ValueError('Unsupported SMTP security mode')
    port = int(config.get('SMTP_PORT') or (465 if security == 'ssl' else 587))
    if not 1 <= port <= 65535:
        raise ValueError('Invalid SMTP port')
    url = urlsplit(public_url)
    local_http = (not config['PRODUCTION'] and url.scheme == 'http'
                  and url.hostname in ('localhost', '127.0.0.1', '::1'))
    if (not url.hostname or (url.scheme != 'https' and not local_http)
            or url.username is not None or url.query or url.fragment):
        raise ValueError('Invalid password reset URL')
    if '\r' in sender or '\n' in sender:
        raise ValueError('Invalid reset email sender')
    return host, port, security, username, password, sender, url


def send_password_reset(settings, recipient, token):
    host, port, security, username, password, sender, url = settings
    link = urlunsplit(url._replace(query=urlencode({'reset': token})))
    message = EmailMessage()
    message['From'] = sender
    message['To'] = recipient
    message['Subject'] = 'Reset your Orenza password'
    message.set_content(
        f'Use this link to reset your Orenza password:\n\n{link}\n\n'
        'The link expires in 15 minutes and can be used once. '
        'If you did not request a reset, you can ignore this email.'
    )
    context = ssl.create_default_context()
    if security == 'ssl':
        connection = smtplib.SMTP_SSL(host, port, timeout=8, context=context)
    else:
        connection = smtplib.SMTP(host, port, timeout=8)
    try:
        if security == 'starttls':
            connection.starttls(context=context)
        if username:
            connection.login(username, password)
        connection.send_message(message)
    finally:
        connection.close()
