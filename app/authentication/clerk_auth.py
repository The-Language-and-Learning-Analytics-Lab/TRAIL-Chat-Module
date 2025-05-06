from functools import wraps
from flask import Flask, request, g, abort
from flask_socketio import SocketIO, disconnect
import os
from clerk_backend_api import Clerk
from app.models.user import User
import logging

logger = logging.getLogger(__name__)
clerk = Clerk(os.environ["CLERK_SECRET_KEY"])

def get_current_user():
    # identical helper for HTTP + WS, but here we assume g.clerk_user or g.auth_state exist
    if hasattr(g, "current_user"):
        return g.current_user
    

    user_id = getattr(g, "user_id", None)
    if not user_id and hasattr(g, "auth_state"):
        state = g.auth_state
        user_id = state.payload.get("sub")
        g.user_id = user_id
        if not user_id:
            raise ConnectionRefusedError("Invalid Clerk token")
        
    if not user_id:
        raise ConnectionRefusedError("Not authenticated")

    local = User.query.filter_by(clerk_id=user_id).first()
    logger.info(f"get_current_user: {user_id} -> {local}")
    if not local:
        raise ConnectionRefusedError("No local user record")

    g.current_user = local
    return local

def clerk_required(f):
    """Decorator to protect individual events once the socket is connected."""
    from functools import wraps
    @wraps(f)
    def wrapped(*args, **kwargs):
        if not hasattr(g, "current_user"):
            # no user on the connection → drop it
            disconnect()
            return
        return f(*args, **kwargs)
    return wrapped