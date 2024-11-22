import sys
from getpass import getpass

import click
import keyring

import pyicloud.exceptions
from pyicloud import PyiCloudService

service_id = "iCloud-access"


def authenticate() -> PyiCloudService:
    api = None
    while api is None:
        email = keyring.get_password(service_id, service_id)
        if not email:
            email = input("Enter E-mail:")
        password = keyring.get_password(service_id, email)
        if not password:
            password = getpass("Enter password:")
        try:
            api = PyiCloudService(email, password)
            keyring.set_password(service_id, service_id, email)
            keyring.set_password(service_id, email, password)
        except pyicloud.exceptions.PyiCloudFailedLoginException:
            api = None

    if api.requires_2fa:
        print("Two-factor authentication required.")
        code = input("Enter the code you received of one of your approved devices: ")
        result = api.validate_2fa_code(code)
        print("Code validation result: %s" % result)

        if not result:
            print("Failed to verify security code")
            sys.exit(1)

        if not api.is_trusted_session:
            print("Session is not trusted. Requesting trust...")
            result = api.trust_session()
            print("Session trust result %s" % result)

            if not result:
                print("Failed to request trust. You will likely be prompted for the code again in the coming weeks")
    elif api.requires_2sa:
        print("Two-step authentication required. Your trusted devices are:")

        devices = api.trusted_devices
        for i, device in enumerate(devices):
            print(
                "  %s: %s" % (i, device.get('deviceName',
                                            "SMS to %s" % device.get('phoneNumber')))
            )

        device = click.prompt('Which device would you like to use?', default=0)
        device = devices[device]
        if not api.send_verification_code(device):
            print("Failed to send verification code")
            sys.exit(1)

        code = click.prompt('Please enter validation code')
        if not api.validate_verification_code(device, code):
            print("Failed to verify verification code")
            sys.exit(1)

    print("Authentication Success!")
    return api
