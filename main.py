from flask import Flask, request, jsonify, send_file, g
from google.cloud import datastore, storage
import os
import requests
from werkzeug.utils import secure_filename
from functools import wraps
from urllib.request import urlopen
import json
from jose import jwt
from google.cloud.exceptions import NotFound
app = Flask(__name__)
db = datastore.Client()
storage_client = storage.Client()
bucket = storage_client.bucket("tarpaulin-avatars-doerinry")  

AUTH0_DOMAIN = os.environ.get("AUTH0_DOMAIN")
CLIENT_ID = os.environ.get("AUTH0_CLIENT_ID")
CLIENT_SECRET = os.environ.get("AUTH0_CLIENT_SECRET")
AUDIENCE = os.environ.get("AUTH0_AUDIENCE")
ALGORITHMS = ["RS256"]
API_IDENTIFIER = AUDIENCE

class AuthError(Exception):
    def __init__(self, error, status_code):
        self.Error = error
        self.status_code = status_code

def get_token_auth_header():
    auth = request.headers.get("Authorization", None)
    if not auth:
        raise AuthError({"Error": "Unauthorized"}, 401)
    parts = auth.split()
    if parts[0].lower() != "bearer":
        raise AuthError({"Error": "Unauthorized"}, 401)
    elif len(parts) == 1:
        raise AuthError({"Error": "Unauthorized"}, 401)
    elif len(parts) > 2:
        raise AuthError({"Error": "Unauthorized"}, 401)
    return parts[1]

def requires_auth(required_role=None):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            try:
                token = get_token_auth_header()
            except Exception:
                raise AuthError({"Error": "Unauthorized"}, 401)
            try:
                jsonurl = urlopen(f"https://{AUTH0_DOMAIN}/.well-known/jwks.json")
                jwks = json.loads(jsonurl.read())

                unverified_header = jwt.get_unverified_header(token)
                rsa_key = next(({
                    "kty": key["kty"],
                    "kid": key["kid"],
                    "use": key["use"],
                    "n": key["n"],
                    "e": key["e"]
                } for key in jwks["keys"] if key["kid"] == unverified_header["kid"]), None)

                if not rsa_key:
                    raise AuthError({"Error": "Unauthorized"}, 401)

                payload = jwt.decode(
                    token,
                    rsa_key,
                    algorithms=ALGORITHMS,
                    audience=API_IDENTIFIER,
                    issuer=f"https://{AUTH0_DOMAIN}/"
                )
            except jwt.ExpiredSignatureError:
                raise AuthError({"Error": "Unauthorized"}, 401)
            except jwt.JWTClaimsError:
                raise AuthError({"Error": "Unauthorized"}, 401)
            except Exception as e:
                raise AuthError({"Error": "Unauthorized"}, 401)

            g.current_user = payload

            # Lookup user in Datastore using sub
            sub = payload.get("sub")
            query = db.query(kind="users")
            query.add_filter("sub", "=", sub)
            user_result = list(query.fetch())

            if not user_result:
                raise AuthError({"Error": "You don't have permission on this resource"}, 403)

            user_entity = user_result[0]
            user_role = user_entity.get("role")
            user_id = user_entity.get("id")

            if required_role and user_role != required_role:
                raise AuthError({"Error": "You don't have permission on this resource"}, 403)

            request.role = user_role
            request.user_id = user_id
            return f(*args, **kwargs)
        return wrapper
    return decorator

@app.route("/users/login", methods=["POST"])
def login():
    data = request.get_json()
    if not data or "username" not in data or "password" not in data:
        return jsonify({"Error": "The request body is invalid"}), 400

    payload = {
        "grant_type": "password",
        "username": data["username"],
        "password": data["password"],
        "audience": AUDIENCE,
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET
    }

    url = f"https://{AUTH0_DOMAIN}/oauth/token"
    res = requests.post(url, json=payload)
    if res.status_code != 200:
        return jsonify({"Error": "Unauthorized"}), 401

    token = res.json()["access_token"]
    return jsonify({"token": token}), 200

def get_avatar_url_if_exists(user_id):
    blob = bucket.blob(f"avatars/{user_id}.png")
    if not blob.exists():
        return False
    return f"{request.url_root.rstrip('/')}/users/{user_id}/avatar"

@app.route("/users", methods=["GET"])
@requires_auth("admin")
def get_all_users():
    query = db.query(kind="users")
    users = list(query.fetch())
    result = [{"id": u["id"], "sub": u["sub"], "role": u["role"]} for u in users]
    return jsonify(result), 200

@app.route('/users/<int:user_id>', methods=['GET'])
@requires_auth()
def get_user(user_id):
    # Get the authenticated user from request context

    # Admins can view any user; others can only view themselves
    if request.role != "admin" and request.user_id != user_id:
        raise AuthError({"Error": "You don't have permission on this resource"}, 403)

    user_key = db.key("users", user_id)
    user = db.get(user_key)
    if not user:
        return jsonify({"Error": "User not found"}), 404

    user_id_val = user.get("id")
    role = user.get("role")
    sub = user.get("sub")
    if not all([user_id_val, role, sub]):
        return jsonify({"Error": "User data incomplete"}), 500

    result = {
        "id": user_id_val,
        "role": role,
        "sub": sub,
    }
    # Add avatar URL if it exists
    avatar_url = get_avatar_url_if_exists(user_id)
    if avatar_url:
        result["avatar_url"] = avatar_url
    if role == "student":
        query = db.query(kind="courses")
        query.add_filter("students", "=", user_id_val)
        result["courses"] = [f"{request.url_root.rstrip('/')}/courses/{course.key.id}" for course in query.fetch()]
    elif role == "instructor":
        query = db.query(kind="courses")
        query.add_filter("instructor_id", "=", user_id_val)
        result["courses"] = [f"{request.url_root.rstrip('/')}/courses/{course.key.id}" for course in query.fetch()]

    return jsonify(result)

@app.route("/users/<int:user_id>/avatar", methods=["POST"])
@requires_auth()
def upload_avatar(user_id):
    if request.user_id != user_id:
        raise AuthError({"Error": "You don't have permission on this resource"}, 403)

    if 'file' not in request.files:
        return jsonify({"Error": "The request body is invalid"}), 400

    file = request.files['file']
    filename = secure_filename(f"{user_id}.png")
    blob = bucket.blob(f"avatars/{filename}")
    blob.upload_from_file(file, content_type='image/png')

    return jsonify({"avatar_url": f"{request.url_root.rstrip('/')}/users/{user_id}/avatar"}), 200

@app.route("/users/<int:user_id>/avatar", methods=["GET"])
@requires_auth()
def get_avatar(user_id):
    if request.user_id != user_id:
        raise AuthError({"Error": "You don't have permission on this resource"}, 403)

    blob = bucket.blob(f"avatars/{user_id}.png")
    if not blob.exists():
        return jsonify({"Error": "Not found"}), 404

    temp_path = f"/tmp/{user_id}.png"
    blob.download_to_filename(temp_path)
    return send_file(temp_path, mimetype='image/png')

@app.route("/users/<int:user_id>/avatar", methods=["DELETE"])
@requires_auth()
def delete_avatar(user_id):
    if request.user_id != user_id:
        return jsonify({"Error": "You don't have permission on this resource"}), 403

    blob = bucket.blob(f"avatars/{user_id}.png")
    if not blob.exists():
        return jsonify({"Error": "Not found"}), 404

    blob.delete()
    return ("", 204)

@app.route("/courses", methods=["POST"])
@requires_auth("admin")
def create_course():
    data = request.get_json()
    required = ["subject", "number", "title", "term", "instructor_id"]
    if not all(k in data for k in required):
        return jsonify({"Error": "The request body is invalid"}), 400

    instructor_key = db.key("users", data["instructor_id"])
    instructor = db.get(instructor_key)
    if not instructor or instructor.get("role") != "instructor":
        return jsonify({"Error": "The request body is invalid"}), 400

    course_key = db.key("courses")
    course = datastore.Entity(key=course_key)
    for k in required:
        course[k] = data[k]
    course["students"] = []
    db.put(course)

    response = dict(course)
    response["id"] = course.key.id
    response["self"] = f"{request.url_root.rstrip('/')}/courses/{course.key.id}"
    return jsonify(response), 201

@app.route("/courses", methods=["GET"])
def get_courses():
    query = db.query(kind="courses")
    query.order = ["subject"]
    offset = int(request.args.get("offset", 0))
    limit = int(request.args.get("limit", 3))
    courses = list(query.fetch(offset=offset, limit=limit))
    next_offset = offset + limit if len(courses) == limit else None

    result = {
        "courses": [
            {**c, "id": c.key.id, "self": f"{request.url_root.rstrip('/')}/courses/{c.key.id}"} for c in courses
        ]
    }
    if next_offset is not None:
        result["next"] = f"{request.url_root.rstrip('/')}/courses?limit={limit}&offset={next_offset}"
    return jsonify(result), 200

@app.route("/courses/<int:course_id>", methods=["GET"])
def get_course(course_id):
    course_key = db.key("courses", course_id)
    course = db.get(course_key)
    if not course:
        return jsonify({"Error": "Not found"}), 404
    result = dict(course)
    result["id"] = course_id
    result["self"] = f"{request.url_root.rstrip('/')}/courses/{course_id}"
    return jsonify(result), 200

@app.route("/courses/<int:course_id>", methods=["PATCH"])
@requires_auth("admin")
def update_course(course_id):
    course_key = db.key("courses", course_id)
    course = db.get(course_key)
    if not course:
        return jsonify({"Error": "Not found"}), 404

    data = request.get_json()
    if "instructor_id" in data:
        instructor = db.get(db.key("users", data["instructor_id"]))
        if not instructor or instructor["role"] != "instructor":
            return jsonify({"Error": "The request body is invalid"}), 400
    for key in data:
        course[key] = data[key]
    db.put(course)

    result = dict(course)
    result["id"] = course_id
    result["self"] = f"{request.url_root.rstrip('/')}/courses/{course_id}"
    return jsonify(result), 200

@app.route("/courses/<int:course_id>", methods=["DELETE"])
@requires_auth("admin")
def delete_course(course_id):
    course_key = db.key("courses", course_id)
    course = db.get(course_key)
    if not course:
        return jsonify({"Error": "Not found"}), 404

    db.delete(course_key)
    return ("", 204)

@app.route("/courses/<int:course_id>/students", methods=["PATCH"])
@requires_auth()
def update_enrollment(course_id):
    course_key = db.key("courses", course_id)
    course = db.get(course_key)
    if not course:
        return jsonify({"Error": "Not found"}), 404

    if request.role != "admin" and request.user_id != course["instructor_id"]:
        raise AuthError({"Error": "You don't have permission on this resource"}, 403)

    data = request.get_json()
    add_ids = data.get("add", [])
    remove_ids = data.get("remove", [])

    if set(add_ids).intersection(remove_ids):
        return jsonify({"Error": "Enrollment data is invalid"}), 409

    for student_id in add_ids + remove_ids:
        u = db.get(db.key("users", student_id))
        if not u or u.get("role") != "student":
            return jsonify({"Error": "Enrollment data is invalid"}), 409

    course["students"] = list(set(course.get("students", [])) - set(remove_ids))
    course["students"].extend([s for s in add_ids if s not in course["students"]])
    db.put(course)
    return ("", 200)

@app.route("/courses/<int:course_id>/students", methods=["GET"])
@requires_auth()
def get_enrollment(course_id):
    course = db.get(db.key("courses", course_id))
    if not course:
        return jsonify({"Error": "Not found"}), 404

    if request.role != "admin" and request.user_id != course["instructor_id"]:
        raise AuthError({"Error": "You don't have permission on this resource"}, 403)

    return jsonify(course.get("students", [])), 200

@app.errorhandler(AuthError)
def handle_auth_error(ex):
    response = jsonify(ex.Error)
    response.status_code = ex.status_code
    return response
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=True)