
FROM --platform=linux/amd64 python:3.12.11-bookworm

RUN pip install --no-cache-dir pgsync==8.0.0 celery redis

WORKDIR /app
USER root

COPY mine_search_sink.py /app/mine_search_sink.py
COPY start.sh /app/start.sh
COPY schema.json /config/schema.json
RUN chmod +x /app/start.sh
RUN chmod 777 /app

ENTRYPOINT ["/app/start.sh"]
