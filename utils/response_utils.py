"""Small helpers for consistent JSON responses.

IMPORTANT: these are used only by the NEW endpoints introduced across
this project's iterations (/api/speech, /api/ocr, /api/hardware/*).
The pre-existing endpoints (/, /api/business-types, /api/records,
/api/risk-assessment, /api/reset) keep their exact original response
shapes, built inline in their routes — nothing that static/js/app.js
already parses has changed shape.
"""
from flask import jsonify


def ok(data=None, status=200):
    body = {"status": "ok"}
    if data:
        body.update(data)
    return jsonify(body), status


def fail(message, status=400, **extra):
    body = {"status": "error", "error": message}
    body.update(extra)
    return jsonify(body), status