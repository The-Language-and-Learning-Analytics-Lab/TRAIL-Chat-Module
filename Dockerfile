FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install gunicorn eventlet boto3
COPY . .
EXPOSE 3000
CMD ["gunicorn", "--worker-class", "eventlet", "--workers", "1", "--bind", "0.0.0.0:3000", "web_app:app", "--access-logfile", "-", "--error-logfile", "-", "-t", "180"]