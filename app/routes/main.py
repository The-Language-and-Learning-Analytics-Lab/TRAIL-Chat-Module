from flask import Blueprint, render_template, redirect, url_for, session, flash, request, current_app
from ..state import active_rooms, active_users
from ..utils import create_pipeline, create_room_dict
from ..services.personality import personality_to_behavior
from typing import Dict, Any, List, Optional
import logging
import time
import uuid


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    """
    Render the main landing page
    ---
    tags:
      - pages
    responses:
      200:
        description: The main landing page
    """
    # Redirect to join page
    return redirect(url_for('experiment.login'))

@main_bp.route('/create_room', methods=['POST'])
def create_room():
    """
    Create a new chat room - Redirected to experiment setup
    """
    return redirect(url_for('experiment.setup_experiment'))

@main_bp.route('/chat')
def chat():
    """
    Chat interface - Redirected to experiment login
    """
    return redirect(url_for('experiment.login'))

@main_bp.route('/join/<room_id>')
def join_room_link(room_id: str):
    """
    Join room link - Redirected to experiment login
    """
    return redirect(url_for('experiment.login'))

@main_bp.route('/join', methods=['POST'])
def join():
    """
    Join room - Redirected to experiment login
    """
    return redirect(url_for('experiment.login'))

@main_bp.route('/join_room', methods=['POST'])
def join_room_post():
    """
    Join room post - Redirected to experiment login
    """
    return redirect(url_for('experiment.login'))

@main_bp.route('/playground')
def playground():
    """
    Render the AI Playground page
    """
    return render_template('playground.html')
