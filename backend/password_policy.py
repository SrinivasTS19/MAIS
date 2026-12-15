import re


DEFAULT_PASSWORDS = {
    "STUDENT": "Student@123",
    "LECTURER": "Lecturer@123",
    "FACULTY_MEMBER": "Lecturer@123",
    "ADMINISTRATIVE_STAFF": "Admin@123",
}

_NEW_PASSWORD_RE = re.compile(r"(?=.*[A-Za-z])(?=.*[0-9])[A-Za-z0-9]{8}\Z")


def is_valid_new_password(password):
    return bool(_NEW_PASSWORD_RE.fullmatch(password))
