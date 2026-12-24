FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY . .

EXPOSE 8050
ENV PYTHONUNBUFFERED=1

RUN useradd --create-home appuser
USER appuser

HEALTHCHECK --interval=30s --timeout=3s CMD python -c \
  "import urllib.request; urllib.request.urlopen('http://localhost:8050/health')"

CMD ["python", "server.py"]