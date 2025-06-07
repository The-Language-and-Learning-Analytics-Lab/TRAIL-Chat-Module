from gevent import monkey
# Patch before any other imports
monkey.patch_all(thread=True, subprocess=True, select=True)

from app import create_app, socketio
import os
from app.utils.utils import get_all_local_ips

app = create_app()

if __name__ == '__main__':
    port = 3000
    all_ips = get_all_local_ips()
    print("\n" + "="*50)
    print("   TRAIL CHAT APP SERVER STARTED")
    print("="*50)
    for ip in all_ips:
        print(f"  http://{ip}:{port}")
    print("="*50 + "\n")
    socketio.run(app, host='0.0.0.0', port=port, debug=False)