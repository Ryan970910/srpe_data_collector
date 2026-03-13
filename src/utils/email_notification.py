from .credential import get_secure_credential
import requests
import os

def email_notification(email_config, subject, email_content):
    data_to_send = {
                "to_emails": email_config['to_emails'],
                "cc_emails": email_config['cc_emails'],
                "bcc_emails": email_config['bcc_emails'],
                "subject": f"{subject}",
                "content": f"{email_content}"         
                }
        
    header_email = email_config['headers']
    credential_name = email_config['credential_name']
    cred_email_api = get_secure_credential(credential_name, None)
    if cred_email_api is not None:
        cc_key = cred_email_api.password
        header_email['X-API-KEY'] = cc_key
        response = requests.post(email_config['api'], 
                                json=data_to_send, 
                                headers=header_email, 
                                timeout=email_config['timeout'])
        
        return response