import os
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

ENV = os.getenv("FLASK_ENV", "development")

if ENV == "production":
    from gevent import monkey
    monkey.patch_all(thread=True, subprocess=True, select=True)

from app import create_app, socketio
from app.utils.utils import get_all_local_ips

# Create Flask app
app = create_app()

def print_server_info(port: int):
    all_ips = get_all_local_ips()
    print("\n" + "="*50)
    print(f"   TRAIL CHAT APP SERVER STARTED [{ENV.upper()}]")
    print("="*50)
    for ip in all_ips:
        print(f"  http://{ip}:{port}")
    print("="*50 + "\n")

if __name__ == "__main__":
    port = int(os.getenv("PORT", 3000))
    print_server_info(port)

    if ENV == "development":
        # Use Flask dev server with auto-reload & debugger
        socketio.run(app, host="0.0.0.0", port=port, debug=True, use_reloader=True)
    else:
        # Production: use gevent for concurrency
        socketio.run(app, host="0.0.0.0", port=port)