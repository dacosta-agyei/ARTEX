#!/bin/sh
# Block every connection the lab app could start on its own (to the internet, this
# host or other containers), then drop all privileges before running it. Replies to
# inbound requests are still allowed. Fails closed: no firewall, no app.
set -eu

iptables -P OUTPUT DROP
iptables -A OUTPUT -o lo -j ACCEPT
iptables -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT

exec setpriv --reuid=10001 --regid=10001 --clear-groups --no-new-privs \
  --inh-caps=-all --bounding-set=-all python -I /srv/app.py
