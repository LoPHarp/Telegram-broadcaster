"""Gateway-independent send errors (п.9). Telethon errors are mapped onto these."""


class SendError(Exception):
    code = "unknown"
    retry = False
    account = False  # the trouble is the account itself, not this chat: the whole mailing has to stop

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


class FileMissing(SendError):
    """An attached file is gone from the disk (moved, deleted, the drive is not plugged in)."""
    code = "file_missing"


class MediaInvalid(SendError):
    """Telegram refused the file itself (broken picture, unsupported format, wrong size)."""
    code = "media_invalid"


class AccountError(SendError):
    """Errors about the account, not about one chat: sending to the other chats would fail the same way."""
    account = True


class AuthLost(AccountError):
    """The login is no longer valid: ended from the phone («Завершить сеанс»), expired, or the key was revoked."""
    code = "auth_lost"


class AccountBanned(AccountError):
    """Telegram deleted or blocked the account."""
    code = "account_banned"


class SpamLimited(AccountError):
    """Telegram limited the account for spam (PEER_FLOOD, USER_RESTRICTED, banned in public groups)."""
    code = "spam_limited"


class AuthError(Exception):
    pass


class PasswordNeeded(AuthError):
    pass


class WrongPassword(AuthError):
    pass
