from app.core.platform import detect_platform

""" platform detection system """

PLATFORM = detect_platform()

if PLATFORM == "Linux":
    from app.systems.linux import PTYManager

elif PLATFORM == "Windows":
    from app.systems.windows import PTYManager

elif PLATFORM == "Mac OS":
    from app.systems.macos import PTYManager

else:
    raise NotImplementedError(
        f"D-CATT does not support {PLATFORM} platform"
    )


