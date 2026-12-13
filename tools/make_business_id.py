"""Print the business id for a phone number + 6-digit PIN (same rule as the web page).
Use it to set BUSINESS_ID in the ESP32 firmware's secrets.h:
    python tools/make_business_id.py 9876543210 123456
"""
import hashlib
import re
import sys


def make_business_id(phone: str, pin: str) -> str:
    digits = re.sub(r"\D", "", phone)
    if not re.fullmatch(r"\d{8,15}", digits):
        raise SystemExit("phone number must have 8 to 15 digits")
    if not re.fullmatch(r"\d{6}", pin.strip()):
        raise SystemExit("PIN must be exactly 6 digits")
    return "u_" + hashlib.sha256(f"swayam-lakshmi:{digits}:{pin.strip()}".encode("utf-8")).hexdigest()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(make_business_id(sys.argv[1], sys.argv[2]))
