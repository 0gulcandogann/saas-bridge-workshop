# NextBridge Ops — the cron job (Ring 2)
# No internet at runtime: terraform, ttyd and the providers are downloaded at build time.

# ---------- build stage: downloads + provider mirror ----------
FROM debian:bookworm-slim@sha256:734a72b3d6142a71993b4bc580ca01d8ca687f77a2c422d96a961d3376b179bc AS fetch

ARG TERRAFORM_VERSION=1.14.3
ARG TERRAFORM_SHA256_AMD64=178b2a602251bb68b94732aceca2cc1023d87597cb83dba92cab31b6689edb4d
ARG TERRAFORM_SHA256_ARM64=fb5b004070e5e438214a74ddca321c22246f799e5cbe1ee9df582528e953f8cc
ARG TTYD_VERSION=1.7.7
ARG TTYD_SHA256_AMD64=8a217c968aba172e0dbf3f34447218dc015bc4d5e59bf51db2f2cd12b7be4f55
ARG TTYD_SHA256_ARM64=b38acadd89d1d396a0f5649aa52c539edbad07f4bc7348b27b4f4b7219dd4165
# BuildKit supplies the target architecture (amd64 | arm64) automatically.
ARG TARGETARCH

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl unzip \
 && rm -rf /var/lib/apt/lists/*

RUN case "${TARGETARCH}" in \
      amd64) TTYD_ASSET=ttyd.x86_64;  TF_SHA="${TERRAFORM_SHA256_AMD64}"; TTYD_SHA="${TTYD_SHA256_AMD64}" ;; \
      arm64) TTYD_ASSET=ttyd.aarch64; TF_SHA="${TERRAFORM_SHA256_ARM64}"; TTYD_SHA="${TTYD_SHA256_ARM64}" ;; \
      *) echo "unsupported architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac \
 && curl -fsSLo /tmp/tf.zip \
      "https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}/terraform_${TERRAFORM_VERSION}_linux_${TARGETARCH}.zip" \
 && echo "${TF_SHA}  /tmp/tf.zip" | sha256sum -c - \
 && unzip /tmp/tf.zip terraform -d /usr/local/bin \
 && curl -fsSLo /usr/local/bin/ttyd \
      "https://github.com/tsl0922/ttyd/releases/download/${TTYD_VERSION}/${TTYD_ASSET}" \
 && echo "${TTYD_SHA}  /usr/local/bin/ttyd" | sha256sum -c - \
 && chmod 755 /usr/local/bin/terraform /usr/local/bin/ttyd

# Provider (tls, local, statefile-rce) versions are pinned in providers.tf.
COPY providers.tf /mirror-src/providers.tf
RUN terraform -chdir=/mirror-src providers mirror -platform=linux_${TARGETARCH} /providers

# ---------- runtime image (no tests) ----------
FROM debian:bookworm-slim@sha256:734a72b3d6142a71993b4bc580ca01d8ca687f77a2c422d96a961d3376b179bc AS runtime

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates cron curl openssl procps \
 && rm -rf /var/lib/apt/lists/* \
 # loginuid can't be written in a container; keep cron's PAM session from failing
 && sed -i '/pam_loginuid.so/s/^/#/' /etc/pam.d/cron /etc/pam.d/login

COPY --from=fetch /usr/local/bin/terraform /usr/local/bin/ttyd /usr/local/bin/
# The mirror is open only to tfuser (and root): maint can't list it.
COPY --from=fetch /providers /usr/share/terraform/providers

# Users: maint (ordinary, home directory not modifiable + writable ctf/), tfuser (cron)
RUN useradd --create-home --shell /bin/bash maint \
 && useradd --create-home --shell /bin/bash tfuser \
 && chown -R root:tfuser /usr/share/terraform/providers \
 && find /usr/share/terraform/providers -type d -exec chmod 750 {} + \
 && find /usr/share/terraform/providers -type f -exec chmod 640 {} + \
 && chown root:root /home/maint && chmod 755 /home/maint \
 && chown root:root /home/maint/.bashrc /home/maint/.profile /home/maint/.bash_logout \
 && install -d -o maint -g maint -m 755 /home/maint/ctf \
 && chmod 700 /home/tfuser \
 # the shared /secrets volume is mounted at a path only root can traverse
 && install -d -o root -g root -m 700 /run/nextbridge /run/nextbridge/secrets \
 # /tmp is not sticky (0777): the host's fs.protected_regular setting (global, can't be
 # set per container) forbids opening another user's file with O_CREAT in a sticky /tmp,
 # and since the local backend keeps its state in /tmp/terraform.tfstate, the behaviour
 # from the article would break.
 && chmod 0777 /tmp

# Pristine copy of tfuser's home (root only). The entrypoint rebuilds
# /home/tfuser from here on every start: `docker compose restart ops` = reset.
RUN install -d -o root -g root -m 700 /opt/nextbridge /opt/nextbridge/tf
COPY --chown=root:root --chmod=600 tf/main.tf /opt/nextbridge/tf/main.tf
COPY --chown=root:root --chmod=600 terraformrc /opt/nextbridge/tf/terraformrc
COPY --chown=root:root --chmod=600 payment_webhook_note.txt /opt/nextbridge/tf/payment_webhook_note.txt
COPY --chmod=644 crontab /etc/cron.d/terraform
COPY --chmod=644 cleanup.cron /etc/cron.d/tfstate-cleanup
COPY --chmod=755 tfstate-cleanup /usr/local/sbin/tfstate-cleanup
# The terminal page: ttyd's own page plus our window styling (generated here, no network at runtime).
COPY ttyd.css make_ttyd_index.sh /tmp/
RUN sh /tmp/make_ttyd_index.sh /tmp/ttyd.css /usr/local/share/ttyd-index.html \
 && chmod 644 /usr/local/share/ttyd-index.html && rm -f /tmp/ttyd.css /tmp/make_ttyd_index.sh /tmp/ttyd-default.html
COPY --chmod=644 motd /etc/motd
COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint.sh
ENV SECRETS_DIR=/run/nextbridge/secrets
EXPOSE 7681
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["ttyd", "--writable", "--port", "7681", \
     "--index", "/usr/local/share/ttyd-index.html", \
     "-t", "titleFixed=NextBridge ops terminal", \
     "-t", "fontSize=15", "-t", "cursorBlink=true", "-t", "cursorStyle=bar", \
     "-t", "fontFamily=JetBrains Mono, SF Mono, Menlo, Consolas, DejaVu Sans Mono, monospace", \
     "-t", "theme={\"background\":\"#1a0d2e\",\"foreground\":\"#d4a5ff\",\"cursor\":\"#fef6ff\",\"cursorAccent\":\"#1a0d2e\",\"selectionBackground\":\"#d4a5ff\",\"selectionForeground\":\"#1a0d2e\",\"black\":\"#1a0d2e\",\"red\":\"#ff6ec7\",\"green\":\"#5ffbf1\",\"yellow\":\"#f9f871\",\"blue\":\"#8b9aff\",\"magenta\":\"#f4a5ff\",\"cyan\":\"#5ffbf1\",\"white\":\"#d4a5ff\",\"brightBlack\":\"#543a6e\",\"brightRed\":\"#ff9adc\",\"brightGreen\":\"#8ffef4\",\"brightYellow\":\"#fbf9a5\",\"brightBlue\":\"#b8c1ff\",\"brightMagenta\":\"#ffc8ff\",\"brightCyan\":\"#8ffef4\",\"brightWhite\":\"#fef6ff\"}", \
     "login"]

# ---------- development: tests included (dev compose: target: with-tests) ----------
FROM runtime AS with-tests
# tests are open to root only (maint can't see them)
COPY --chmod=700 tests /tests

# ---------- default (published) image: no tests. Must be the last stage. ----------
FROM runtime AS final
