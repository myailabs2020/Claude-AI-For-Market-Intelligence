import re

class PIISanitizer:
    """
    Basic regex-based sanitizer. 
    In Enterprise, use Microsoft Presidio or similar libraries.
    """
    EMAIL_REGEX = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    PHONE_REGEX = r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'

    @staticmethod
    def clean(text: str) -> str:
        text = re.sub(PIISanitizer.EMAIL_REGEX, "[EMAIL_REDACTED]", text)
        text = re.sub(PIISanitizer.PHONE_REGEX, "[PHONE_REDACTED]", text)
        return text