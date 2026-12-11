FROM python:3.11-slim
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
COPY src src
COPY examples examples
CMD ["python", "-m", "glyphyard", "--dir", "/yard", "serve", "--host", "0.0.0.0", "--port", "8080"]
