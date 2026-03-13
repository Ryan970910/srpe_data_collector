import smtplib, ssl
import sys
import traceback
from logging import Logger
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

class Notification:
    def __init__(self, email_config, logger: Logger):
        self.email_config = email_config
        self.logger = logger
        
    def send_email(self, sender_email, to_emails, cc_emails=None, bcc_emails=None, subject=None, email_content=None):
        func_name = sys._getframe().f_code.co_name
        if sender_email is None:
            from_email_display = f"{self.email_config['sender_name']} <{self.email_config['sender_email']}>"
            from_email = self.email_config['sender_email']
        else:
            from_email_display = sender_email
            from_email = sender_email
            
        # Create an SMTP session
        with smtplib.SMTP(self.email_config['smtp_server'], self.email_config['smtp_port']) as server:
            # Start TLS for security
            if self.email_config['smtp_server'].strip() != "":
                context = ssl.create_default_context()
                server.starttls(context=context)

            # Login with your email account
            # server.login(email_config['smtp_username'], email_config['smtp_password'])

            # Create MIME object
            msg = MIMEMultipart()
            msg['From'] = from_email_display
            msg['To'] = ', '.join(to_emails)
            all_emails = []
            all_emails.extend(to_emails)
            if cc_emails is not None and len(cc_emails) > 0:
                msg['Cc'] = ', '.join(cc_emails)
                all_emails.extend(cc_emails)
            if bcc_emails is not None and len(bcc_emails) > 0:
                msg['Bcc'] = ', '.join(bcc_emails)
                all_emails.extend(bcc_emails)
            msg['Subject'] = subject

            # Attach the HTML content to the email
            msg.attach(MIMEText(email_content, 'html'))

            try:
                # Send the email
                if self.email_config['smtp_server'].strip() != "":                
                    server.sendmail(from_email, all_emails, msg.as_string())
                self.logger.info(f'email to {all_emails}:' + chr(13) + email_content)                    
                self.logger.info('email sent:' + chr(13) + email_content)                    
            except Exception as err:
                self.logger.error(f'{func_name}: Error: {err}')
                self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
