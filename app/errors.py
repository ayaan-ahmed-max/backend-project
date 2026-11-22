from flask import jsonify # jsonify turns a python dictionary into a JSON response


class ApiError(Exception): # ApiError is a kind of Exception, so Python lets us 'raise' it
    """ An error to send back to the client in our shared error format """

    def __init__(self, code, message, field=None): # this runs when someone writes ApiError(422, "...", "rating")
        super().__init__(message)   # also gives message to Exception, so it shows properly in logs
        self.code = code # the HTTP status code e.g 422
        self.message = message # what went wrong, in plain words
        self.field = field # which field caused it; None when it isnt about one field 

def handle_api_error(err): # Flask calls this whenever an ApiError is raised anywhere
    body = {
        "error": { # everything sits inside one "error" key, the same in ever slice
            "code": err.code,
            "message": err.message,
            "field": err.field, # None here becomes null in the JSON
        }
    }
    return jsonify(body), err.code # send the JSON, with a status code that matches the code inside

def register_error_handlers(app): # create_app() will call this once when the app starts
    app.register_error_handler(ApiError, handle_api_error) # "for any ApiError, use handle_api_error"