FROM python:3.12-slim

WORKDIR /app

# Slim web stack only (see requirements.txt). No OpenCV/GL system libs needed.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# Default: run the gateway. docker-compose overrides this per service.
CMD ["uvicorn", "services.gateway.main:app", "--host", "0.0.0.0", "--port", "8000"]
