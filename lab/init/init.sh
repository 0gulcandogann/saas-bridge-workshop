#!/bin/sh
# Keep existing secrets across restarts (only refresh the default attendee name); otherwise generate.
if [ -s /secrets/webhook_secret ]; then
  printf '%s' "${ATTENDEE_NAME:-Thirsty Attendee}" > /secrets/attendee_name
else
  python /init/gen_secrets.py /secrets
fi
chmod 0644 /secrets/*
