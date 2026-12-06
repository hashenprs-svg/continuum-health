# SPDX-License-Identifier: Apache-2.0

"""Typed errors for CONTINUUM Core. The application maps each to an HTTP status."""


class CoreError(Exception):
    status = 400
    code = "error"

    def __init__(self, detail: str = ""):
        super().__init__(detail)
        self.detail = detail


class NotAuthorised(CoreError):
    status = 403
    code = "not_authorised"


class Conflict(CoreError):
    status = 409
    code = "conflict"


class Invalid(CoreError):
    status = 422
    code = "invalid"


class NotFound(CoreError):
    status = 404
    code = "not_found"


class Unavailable(CoreError):
    status = 503
    code = "unavailable"
