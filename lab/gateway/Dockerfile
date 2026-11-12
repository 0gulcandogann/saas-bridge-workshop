FROM python:3.12-slim
COPY tcp_forward.py /gateway/tcp_forward.py
CMD ["python", "-u", "/gateway/tcp_forward.py", "7681", "ops", "7681"]
