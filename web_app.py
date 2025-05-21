import gevent.monkey
gevent.monkey.patch_all(thread=False, subprocess=True)  # Disable thread patching but keep subprocess

from app import create_app, socketio
import os
from app.utils.utils import get_all_local_ips

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 3000))
    
    # Get all possible local IPs
    local_ips = get_all_local_ips()
    
    # Print access URLs
    print("\nAccess the app at:")
    for ip in local_ips:
        print(f"http://{ip}:{port}")
    
    socketio.run(app, host='0.0.0.0', port=port, debug=True)