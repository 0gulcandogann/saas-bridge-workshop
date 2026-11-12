#!/bin/sh
# Keep existing secrets across restarts (only refresh team name); otherwise generate.
if [ -s /secrets/webhook_secret ]; then
  printf '%s' "$TEAM_NAME" > /secrets/team_name
else
  python /init/gen_secrets.py /secrets
fi
chmod 0644 /secrets/*
