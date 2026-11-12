FROM python:3.12-slim
COPY gen_secrets.py init.sh /init/
RUN chmod 755 /init/init.sh
CMD ["sh", "/init/init.sh"]
