import keyring

def get_secure_credential(credential_name, user_name):
    try:
        cred = keyring.get_credential(credential_name, user_name)
        return cred
    except Exception as e:
        print(f"Error retrieving passkey: {e}")
        return None