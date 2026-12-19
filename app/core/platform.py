import sys

def detect_platform() -> sys:
    """To update on which system D-CATT is running on"""

    if sys.platform.startswith("linux"):
        return "Linux"

    if sys.platform == "win32":
        return "Windows"

    if sys.platform == "darwin":
        return "Mac OS"

    return "unsupported"