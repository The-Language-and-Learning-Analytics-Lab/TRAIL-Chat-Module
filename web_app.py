import eventlet
eventlet.monkey_patch()

from app import create_app, socketio
from app.utils import get_all_local_ips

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
    socketio.run(app, host='0.0.0.0', port=port, debug=True)