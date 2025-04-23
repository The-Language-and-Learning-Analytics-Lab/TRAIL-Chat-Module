from flask import request, g
from clerk_backend_api import Clerk
from clerk_backend_api.jwks_helpers import AuthenticateRequestOptions
from functools import wraps
from app.models.user import User
from app.extensions import db
from flask import jsonify
import os

clerk_sdk = Clerk(os.getenv('CLERK_SECRET_KEY'))

def authenticate_request():
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None

    class ClerkRequest:
        def __init__(self, headers, cookies):
            self.headers = headers
            self.cookies = cookies

    headers = {
        "Authorization": auth_header,
        "Host": request.host,
        "User-Agent": request.user_agent.string,
    }

    clerk_request = ClerkRequest(headers=headers, cookies=request.cookies)

    request_state = clerk_sdk.authenticate_request(
        clerk_request,
        AuthenticateRequestOptions(
            authorized_parties=[
                "http://localhost:3000",
                "http://192.168.1.52:3000",
            ]
        )
    )

    if not request_state.is_signed_in:
        return None

    g.clerk_user = clerk_sdk.users.get(request_state.payload['sub'])
    g.clerk_token = request_state.token
    g.clerk_payload = request_state.payload
    return g.clerk_user

def clerk_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = authenticate_request()
        if not user:
            return jsonify({"message": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated_function

def get_current_user():
    if not hasattr(g, 'clerk_user'):
        return None

    clerk_id = g.clerk_user.id

    user = User.query.filter_by(clerk_id=clerk_id).first()

    if not user:
        user = User(
            clerk_id=clerk_id,
            username=g.clerk_user.username or g.clerk_user.email.split("@")[0],
            email=g.clerk_user.email,
            image=g.clerk_user.image_url,
            user_type='participant',
        )
        db.session.add(user)
        db.session.commit()

    return user