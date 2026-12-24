FROM python:3.12-slim
WORKDIR /app
COPY . /app
RUN mkdir -p /app/server_data
CMD ["python", "server.py"]
