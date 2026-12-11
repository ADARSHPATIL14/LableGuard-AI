from flask import jsonify


def api_success(data=None, message=None, status_code=200, meta=None):
    payload = {"success": True}
    if message is not None:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    if meta is not None:
        payload["meta"] = meta
    return jsonify(payload), status_code


def api_error(message, status_code=400, code="BAD_REQUEST", details=None):
    payload = {
        "success": False,
        "error_code": code,
        "message": message,
        "error": {
            "code": code,
            "message": message,
        },
    }
    if details is not None:
        payload["error"]["details"] = details
    return jsonify(payload), status_code
