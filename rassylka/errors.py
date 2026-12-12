"""Gateway-independent send errors (п.9). Telethon errors are mapped onto these."""


class SendError(Exception):
    code = "unknown"
    retry = False

    def __init__(self, message: str = "", seconds: int = 0):
        super().__init__(message or self.code)
        self.seconds = seconds


class FloodWait(SendError):
    code = "flood_wait"
    retry = True


class SlowMode(SendError):
    code = "slow_mode"
    retry = True


class WriteForbidden(SendError):
    code = "write_forbidden"


class Banned(SendError):
    code = "banned"


class ChatNotFound(SendError):
    code = "chat_not_found"


class NetworkError(SendError):
    code = "network"
    retry = True


class DeleteFailed(SendError):
    code = "delete_failed"


class TooLong(SendError):
    code = "too_long"


class AuthError(Exception):
    pass


class PasswordNeeded(AuthError):
    pass


class WrongPassword(AuthError):
    pass
