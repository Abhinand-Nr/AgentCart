class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class BadRequestError(AppError):
    status_code = 400
    code = "bad_request"

class ConflictError(AppError):
    status_code = 409
    code = "conflict"

class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"

class PolicyRejectedError(AppError):
    status_code = 403
    code = "policy_rejected"