"""Centralized exception handlers for MongoDB, validation, and domain errors."""

import logging
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pymongo.errors import DuplicateKeyError, OperationFailure, PyMongoError

logger = logging.getLogger("stylehub.errors")


class DomainError(Exception):
    """Base application business-logic exception."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(DomainError):
    def __init__(self, message: str = "Resource not found"):
        super().__init__(message, status.HTTP_404_NOT_FOUND)


class ConflictError(DomainError):
    def __init__(self, message: str = "Resource already exists or conflicts"):
        super().__init__(message, status.HTTP_409_CONFLICT)


class ForbiddenError(DomainError):
    def __init__(self, message: str = "You are not authorized to perform this action"):
        super().__init__(message, status.HTTP_403_FORBIDDEN)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.exception_handler(DuplicateKeyError)
    async def duplicate_key_handler(_: Request, exc: DuplicateKeyError) -> JSONResponse:
        logger.warning("MongoDB DuplicateKeyError: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": "A record with that unique identifier already exists."},
        )

    @app.exception_handler(OperationFailure)
    async def operation_failure_handler(_: Request, exc: OperationFailure) -> JSONResponse:
        if exc.code == 121:
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                content={"detail": "Document failed MongoDB schema validation."},
            )
        logger.error("MongoDB OperationFailure: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Database operation failed."},
        )

    @app.exception_handler(PyMongoError)
    async def pymongo_error_handler(_: Request, exc: PyMongoError) -> JSONResponse:
        logger.error("MongoDB PyMongoError: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database temporarily unavailable."},
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(_: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": str(exc)},
        )
