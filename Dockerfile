FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=18420 \
    NO_BROWSER=1 \
    DISABLE_SHUTDOWN=1

WORKDIR /app

COPY server.py flow_core.py mcp_server.py index.html ./
COPY css ./css
COPY js ./js

RUN mkdir -p /app/diagrams /app/exports

EXPOSE 18420

CMD ["python", "-B", "server.py"]
