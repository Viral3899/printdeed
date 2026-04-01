from __future__ import annotations

import logging
from typing import Any, MutableMapping, Optional


class EnvelopeIdFilter(logging.Filter):
    

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003 (filter)
        if not hasattr(record, "envelope_id"):
            record.envelope_id = "-"
        return True


def configure_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    root.setLevel(level)

    handler = logging.StreamHandler()
    handler.addFilter(EnvelopeIdFilter())
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s %(levelname)s envelope_id=%(envelope_id)s %(name)s - %(message)s"
        )
    )

    root.handlers.clear()
    root.addHandler(handler)


class EnvelopeLoggerAdapter(logging.LoggerAdapter):
    def process(self, msg: str, kwargs: MutableMapping[str, Any]):
        extra = dict(self.extra)
        extra.update(kwargs.get("extra") or {})
        kwargs["extra"] = extra
        return msg, kwargs


def get_logger(name: str, envelope_id: Optional[str] = None) -> EnvelopeLoggerAdapter:
    base = logging.getLogger(name)
    return EnvelopeLoggerAdapter(base, {"envelope_id": envelope_id or "-"})

