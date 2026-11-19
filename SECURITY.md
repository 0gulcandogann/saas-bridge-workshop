# Security policy

This repository is a **deliberately vulnerable training lab** for a security workshop. It is meant to be run only on your own machine, on a local network.

## What is intentional

The weaknesses the workshop is about are intentional, and they are the point of the lab. Please do not report them as vulnerabilities:

- how SaaSBot, the AI support assistant, treats the text it reads;
- the scheduled infrastructure job in the `ops` container and what it trusts;
- the payment webhook and how the ticket office decides to issue a ticket;
- the fact that secrets are readable inside the lab by design, and the catch-up commands in the guides;
- the ticket office's port being published on the host without authentication, and its order lookup by account: Ring 3 is played from the participant's own computer, so the port has to be open (it still binds to `127.0.0.1` by default).

Hints and solutions are intentionally kept out of the repository, but how the lab works can be read from its source. That is accepted.

## What we do want to hear about

Problems that could affect the person running the lab, beyond the exercise itself:

- a way for the lab to reach beyond the participant's own machine (for example a port that is exposed to the network by default, or a container escape);
- secrets leaking outside the lab, including the AI key saved on the `/setup` page;
- weaknesses in the participant zip, the Docker images or the GitHub Actions workflow that publishes them;
- anything that makes the lab behave dangerously when it is run exactly as the instructions say.

## How to report

Please use GitHub's **private vulnerability reporting** (the *Security* tab of this repository, then *Report a vulnerability*). If that option is not available, open an issue that only asks for a private way to get in touch, without technical details.

## Supported versions

Only the latest tagged release (currently `v1`) and the `main` branch are maintained.

## For people running the lab

Keep it on `127.0.0.1` (the default), do not expose its ports to the internet, and do not point the techniques taught here at systems you do not own or have written permission to test.
