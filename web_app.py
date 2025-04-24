from flask import Flask
from flasgger import Swagger
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
swagger = Swagger(app)

logger.info("Swagger UI is up and running.")
from app import create_app, socketio
from app.utils import get_all_local_ips
from dotenv import load_dotenv
import os

load_dotenv(dotenv_path="Bolt/trail_env/.env") 

print("✅ OpenAI Key from .env:", os.getenv("OPENAI_API_KEY"))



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