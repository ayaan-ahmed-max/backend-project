from flask import jsonify, current_app  # jsonify builds JSON responses; current_app is whichever app is running
from werkzeug.exceptions import HTTPException  # the parent class of all of Flask's built-in errors (404, 405, 400...)


def error_response(code, message, field=None):  # the ONLY place the error body is built, so it can't drift
    """Build our shared error body and return it with the status code."""

    body = {
        "error": {
            "code": code,
            "message": message,
            "field": field,
        }
    }

    return jsonify(body), code


class ApiError(Exception):  # ApiError is a kind of Exception, so routes can `raise` it
    """An error to send back to the client in our shared error format."""

    def __init__(self, code, message, field=None):  # runs when someone writes ApiError(422, "...", "rating")
        super().__init__(message)  # also gives the message to Exception, so it shows properly in logs
        self.code = code  # the HTTP status code, e.g. 422
        self.message = message  # what went wrong, in plain words
        self.field = field  # which input caused it; None when no single input is to blame


def handle_api_error(err):  # Flask calls this when an ApiError is raised
    return error_response(err.code, err.message, err.field)  # hand the three values to the one builder


# 405 stays as 405: it's a different problem with no equivalent in our six contract codes.
# 415 becomes 400 because, from the client's side, it's the same problem as broken JSON.
HTTP_MESSAGES = {  # our own wording for Flask's built-in errors, looked up by status code
    400: "request body must be valid JSON",  # Flask raises 400 when the JSON can't be read
    404: "resource not found",  # no route matches the URL
    405: "method not allowed",  # the route exists, but not for this method (e.g. GET on a POST-only route)
    415: "request body must be valid JSON",  # body sent without Content-Type: application/json
}


def handle_http_error(err):  # Flask calls this for any of its built-in errors
    code = 400 if err.code == 415 else err.code  # 415 isn't in our contract, so we send 400 instead
    message = HTTP_MESSAGES.get(err.code, err.name.lower())  # our wording if we have one, otherwise Flask's name, e.g. "not found"
    return error_response(code, message)


def handle_unexpected_error(err):  # Flask calls this for any other error, i.e. a crash in our code
    current_app.logger.exception(err)  # prints the full error and where it happened to OUR terminal
    return error_response(code=500, message="internal server error")


def register_error_handlers(app):  # Victor's create_app() calls this once, when the app starts
    app.register_error_handler(ApiError, handle_api_error)  # our own errors -> handle_api_error
    app.register_error_handler(HTTPException, handle_http_error)
    app.register_error_handler(Exception, handle_unexpected_error)
    # Order doesn't matter: Flask always picks the most specific match, so ApiError still beats Exception

def reject_unknown_fields(data, allowed): # data = the request body, allowed = the field names this endpoint accepts
    """raise 400 if the body isnt a JSON object or contains a field the endpoint doesnt accept"""
    if not isinstance(data, dict): # is the body NOT a dictionary e.g someone sent 1 or "hello"
        raise ApiError(400, "request body must be a JSON object") # then stop here with a 400

    for key in data: # go through every field name in the body, one at a time
        if key not in allowed: # this checks if the field name is missing from the allowed list
            raise ApiError(400, f"unknown field: {key}", key) # then stop with a 400 naming that field


def require_fields(data, required):
    """ raise 400 if the body isn't a JSON object or data is missing from the required field """
    if not isinstance(data, dict): # guard the function, so it checks if the body is a dictionary before looping
        raise ApiError(400, "request body must be a JSON object") # raise ApiError if it isn't the correct type

    for name in required:   # this runs through the required fields
        if name not in data: # is this required field missing from the body?
            raise ApiError(400, f"{name} is required", name)