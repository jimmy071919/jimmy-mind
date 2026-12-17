FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=18420 \
    DATA_DIR=/app/data \
    ALLOW_REGISTRATION=1 \
    ALLOW_SHUTDOWN=0

WORKDIR /app

COPY server.py auth_db.py flow_core.py mcp_server.py index.html ./
COPY css ./css
COPY js ./js

RUN mkdir -p /app/data /app/diagrams /app/exports

EXPOSE 18420

CMD ["python", "-B", "server.py"]
