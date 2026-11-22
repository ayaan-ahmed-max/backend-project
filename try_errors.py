from flask import Flask, request  # request lets a route read the incoming body
from app.errors import ApiError, register_error_handlers

app = Flask(__name__)
register_error_handlers(app)  # attach our three error handlers to this test app


# Piece 1 tests: our own errors
@app.route("/boom")
def boom():
    raise ApiError(422, "rating must be a whole number between 1 and 10", "rating")


@app.route("/boom-nofield")
def boom_nofield():
    raise ApiError(401, "authentication required")


# Piece 2 tests: Flask's own errors and crashes
@app.route("/post-only", methods=["POST"])  # only accepts POST, so a browser visit (GET) gives 405
def post_only():
    return {"ok": True}


@app.route("/echo", methods=["POST"])  # sends the JSON body straight back; broken JSON gives 400
def echo():
    return request.get_json()


@app.route("/crash")  # a deliberate bug, to test the catch-all handler
def crash():
    return 1 / 0


if __name__ == "__main__":
    app.run(debug=True)