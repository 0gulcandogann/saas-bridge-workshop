# SipSaaS Ops — "Oktay'ın cron'u" (Halka 2)
# Çalışma anında internet yok: terraform, ttyd ve provider'lar build'de indirilir.

# ---------- build aşaması: indirmeler + provider mirror ----------
FROM debian:bookworm-slim AS fetch

ARG TERRAFORM_VERSION=1.14.3
ARG TERRAFORM_SHA256=178b2a602251bb68b94732aceca2cc1023d87597cb83dba92cab31b6689edb4d
ARG TTYD_VERSION=1.7.7
ARG TTYD_SHA256=8a217c968aba172e0dbf3f34447218dc015bc4d5e59bf51db2f2cd12b7be4f55

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl unzip \
 && rm -rf /var/lib/apt/lists/*

RUN curl -fsSLo /tmp/tf.zip \
      "https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}/terraform_${TERRAFORM_VERSION}_linux_amd64.zip" \
 && echo "${TERRAFORM_SHA256}  /tmp/tf.zip" | sha256sum -c - \
 && unzip /tmp/tf.zip terraform -d /usr/local/bin \
 && curl -fsSLo /usr/local/bin/ttyd \
      "https://github.com/tsl0922/ttyd/releases/download/${TTYD_VERSION}/ttyd.x86_64" \
 && echo "${TTYD_SHA256}  /usr/local/bin/ttyd" | sha256sum -c - \
 && chmod 755 /usr/local/bin/terraform /usr/local/bin/ttyd

# Provider'lar (tls, local, statefile-rce) sürümleri providers.tf'de sabit.
COPY providers.tf /mirror-src/providers.tf
RUN terraform -chdir=/mirror-src providers mirror -platform=linux_amd64 /providers

# ---------- çalışma imajı ----------
FROM debian:bookworm-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates cron curl openssl procps \
 && rm -rf /var/lib/apt/lists/* \
 # container'da loginuid yazılamaz; cron'un PAM oturumu düşmesin
 && sed -i '/pam_loginuid.so/s/^/#/' /etc/pam.d/cron /etc/pam.d/login

COPY --from=fetch /usr/local/bin/terraform /usr/local/bin/ttyd /usr/local/bin/
# Mirror yalnızca tfuser'a (ve root'a) açık: bakim listeleyemez.
COPY --from=fetch /providers /usr/share/terraform/providers

# Kullanıcılar: bakim (sıradan, ev dizini değiştirilemez + yazılabilir ctf/), tfuser (cron)
RUN useradd --create-home --shell /bin/bash bakim \
 && useradd --create-home --shell /bin/bash tfuser \
 && chown -R root:tfuser /usr/share/terraform/providers \
 && find /usr/share/terraform/providers -type d -exec chmod 750 {} + \
 && find /usr/share/terraform/providers -type f -exec chmod 640 {} + \
 && chown root:root /home/bakim && chmod 755 /home/bakim \
 && chown root:root /home/bakim/.bashrc /home/bakim/.profile /home/bakim/.bash_logout \
 && install -d -o bakim -g bakim -m 755 /home/bakim/ctf \
 && chmod 700 /home/tfuser \
 # paylaşılan /secrets volume'u yalnızca root'un geçebildiği bir yola bağlanır
 && install -d -o root -g root -m 700 /run/sipsaas /run/sipsaas/secrets \
 # /tmp sticky değil (0777): host'un fs.protected_regular ayarı (global, container'a
 # özel ayarlanamaz) sticky /tmp'de başka kullanıcının dosyasını O_CREAT ile açmayı
 # engeller ve local backend state'i /tmp/terraform.tfstate'te tutulduğu için
 # makaledeki davranış bozulur.
 && chmod 0777 /tmp

# tfuser'ın evinin bozulmamış kopyası (yalnızca root). entrypoint her açılışta
# /home/tfuser'ı buradan yeniden kurar: `docker compose restart ops` = sıfırlama.
RUN install -d -o root -g root -m 700 /opt/sipsaas /opt/sipsaas/tf
COPY --chown=root:root --chmod=600 tf/main.tf /opt/sipsaas/tf/main.tf
COPY --chown=root:root --chmod=600 terraformrc /opt/sipsaas/tf/terraformrc
COPY --chown=root:root --chmod=600 odeme_webhook_notu.txt /opt/sipsaas/tf/odeme_webhook_notu.txt
COPY --chmod=644 crontab /etc/cron.d/terraform
COPY --chmod=644 cleanup.cron /etc/cron.d/tfstate-cleanup
COPY --chmod=755 tfstate-cleanup /usr/local/sbin/tfstate-cleanup
COPY --chmod=644 motd /etc/motd
COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint.sh
# testler yalnızca root'a açık (bakim göremez)
COPY --chmod=700 tests /tests

ENV SECRETS_DIR=/run/sipsaas/secrets
EXPOSE 7681
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["ttyd", "--writable", "--port", "7681", "login"]
