# PowerChannel Online on a Google Cloud VM

An always-on home for one bot's remote MCP server (section 4b of
[telegram.md](telegram.md)), reachable by a claude.ai custom connector at a
stable `https://<machine>.<tailnet>.ts.net/mcp`. About 15 minutes, all in a
browser.

## Cost

Google's Free Tier (checked 2026-12-21, [terms](https://docs.cloud.google.com/free))
covers one non-preemptible **e2-micro** per month in **us-west1, us-central1 or
us-east1**, **30 GB-months of standard persistent disk** and 1 GB of outbound
traffic from North America. Two things are easy to get wrong:

- The disk must be **pd-standard**. The Console default (balanced) is billed.
- The VM's **external IPv4 address is billed** separately at list price
  $0.005/hour (about $3.65/month); the Free Tier terms do not list it. The VM
  needs it to reach Telegram, GitHub and Tailscale. Nothing listens on it:
  no inbound firewall rule is added.

PowerChannel's own traffic is small text, far below 1 GB a month.

## Why Tailscale Funnel

Funnel gives a stable public HTTPS name (`<machine>.<tailnet>.ts.net`) with a
real certificate, with no domain, no open inbound port and no reverse proxy.
It is free on every Tailscale plan. A Cloudflare *named* tunnel is just as
stable but needs a domain on Cloudflare; a Cloudflare *quick* tunnel changes
URL on every restart, which breaks the connector.

## 1. Create the VM (Cloud Shell)

Open [Cloud Shell](https://shell.cloud.google.com) in the project you want to
use (`gcloud config set project <PROJECT_ID>`), then:

```sh
gcloud services enable compute.googleapis.com
gcloud compute instances create powerchannel \
  --zone=us-central1-a \
  --machine-type=e2-micro \
  --image-family=debian-13 --image-project=debian-cloud \
  --boot-disk-size=10GB --boot-disk-type=pd-standard
```

If `debian-13` is not found, use `--image-family=debian-12`. Any of the three
free regions works; pick the zone with `gcloud compute zones list --filter=region:us-west1`.

## 2. Bring the profile

`engineering.json` was written by `pair` on the engineering host (on Windows:
`%LOCALAPPDATA%\PowerChannelOnline\profiles\engineering.json`). It holds no
token, but private group and member IDs. Either upload it with the SSH
window's **Upload file** button (it lands in your home directory), or let the
script ask you to paste it.

## 3. Run the bootstrap on the VM

```sh
gcloud compute ssh powerchannel --zone=us-central1-a
# on the VM:
curl -fsSLo bootstrap.sh https://raw.githubusercontent.com/CynaCons/PowerChannel/feat/telegram-transport-mvp/deploy/gcp/bootstrap.sh
bash bootstrap.sh
```

It stops twice for you:

1. **Bot token** at a hidden prompt. Paste the engineering bot's token; nothing
   is shown and nothing is logged.
2. **Tailscale login link**, and, if Funnel is not yet allowed on your
   tailnet, a second link to allow it. Open each in your browser.

It ends by printing the connector URL. Running it again updates PowerChannel
and changes nothing else.

## 4. Before connecting: stop every other copy of this bot

Telegram gives a bot's updates to one reader only. Stop the engineering bot
everywhere else first: the Surface stdio server (`claude mcp remove
powerchannel-online` there) and any earlier HTTP server on another machine
(stop its process, and `sudo tailscale funnel reset` on that machine).

## 5. Add the connector

claude.ai > Settings > Connectors > Add custom connector, URL
`https://<machine>.<tailnet>.ts.net/mcp`, no OAuth client ID or secret.
Click Connect. On the PowerChannel page that opens, enter the server secret,
which you read on the VM:

```sh
~/.powerchannel-online/venv/bin/python -m powerchannel.telegram http-secret
```

Type it into that page only, never into a chat.

## Operating it

- Logs: `sudo journalctl -u powerchannel-online -f`
- Restart: `sudo systemctl restart powerchannel-online`
- Health: `curl https://<machine>.<tailnet>.ts.net/health` answers `ok`
- Sign every client out: delete `~/.local/share/powerchannel/telegram/*.oauth.json`
  and restart. Rotate the secret by deleting `http.secret`, re-running the
  bootstrap, and reconnecting.
- Stop for good: `sudo systemctl disable --now powerchannel-online`,
  `sudo tailscale funnel reset`, then delete the VM.
