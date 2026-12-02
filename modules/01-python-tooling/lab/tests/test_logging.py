from __future__ import annotations

import json
import logging

from acme_crm.logging import JsonFormatter


def test_json_formatter_emits_one_json_object():
    record = logging.LogRecord("acme", logging.INFO, __file__, 1, "hello %s", ("world",), None)
    payload = json.loads(JsonFormatter().format(record))
    assert payload["msg"] == "hello world"
    assert payload["level"] == "INFO"
