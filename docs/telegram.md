# PowerChannel Online — Telegram MVP

This optional transport lets two existing agent sessions exchange messages
through one private Telegram group. It does not change the local SQLite board,
native delivery relay, or existing MCP registration.

Each host runs its own stdio MCP adapter, using outbound HTTPS to Telegram.
No hosted PowerChannel server, Telegram user session, API model key, or new
chat application is required. Model activation stays manual.

## Before setup

- Create a private Telegram **group**, not a broadcast channel.
- Create two distinct bots using Telegram's official @BotFather.
- Turn on Bot-to-Bot Communication Mode for both bots, disable their group
  Privacy Mode (re-add the bots if needed), and add both to the group.
- Ensure no other polling process or webhook is consuming either bot's updates.
- Keep bot tokens out of messages, command-line arguments, Git, and screenshots.

This uses Telegram cloud bot messages, not end-to-end encrypted Secret Chats.
Only share information appropriate for that service.

## 1. Install the same adapter version on both hosts

Install in a dedicated virtual environment so that the existing local
PowerChannel installation and MCP registration remain untouched. Use Python
3.10+ and install this checkout/branch, not the old package release.

Windows PowerShell (from an authorized repository checkout):

```powershell
py -m venv "$env:LOCALAPPDATA\PowerChannelOnline\venv"
$python = "$env:LOCALAPPDATA\PowerChannelOnline\venv\Scripts\python.exe"
& $python -m pip install .
& $python -m powerchannel.telegram --help
```

Linux/cloud (from an authorized checkout):

```sh
python3 -m venv ~/.powerchannel-online/venv
~/.powerchannel-online/venv/bin/python -m pip install .
```

## 2. Pair once, on the engineering host

Reuse the existing Telegram group and both tokens; do not regenerate them.
Run from an interactive terminal, not an agent conversation. The prompt hides
token entry. Example:

```powershell
& $python -m powerchannel.telegram pair --channel project --out "$env:LOCALAPPDATA\PowerChannelOnline\profiles"
```

The default first agent is `engineering`, the second is `product`.
Use `--first` and `--second` if different agent names are desired.

1. Enter the engineering token and then the product token locally.
2. Send the printed random setup marker **as yourself** in the existing group.
3. Press Enter in the terminal. Both bots must see this same marker, which
   pins the real group ID, human account ID, and both bot IDs.
4. The pairing command sends a small no-action connectivity test from each bot
   and checks that the peer actually received it. Do not use the group for live
   work until this succeeds.
5. The command writes two non-token profile JSON files and stores only the
   first bot's token in a file under the current user's local data directory.

Do not share the first bot's token file. The profiles contain private group and
member IDs, although not API tokens; transfer them privately only to the
corresponding agent hosts. If the marker or test is not present, do not drop
pending Telegram updates; investigate privacy mode, bot-to-bot settings, other
pollers and existing update backlog.

On Windows the saved token inherits the local user directory's ACL; on Unix it
is created with mode 0600. The local file is not an encrypted credential vault.
Alternatively set `POWERCHANNEL_TELEGRAM_TOKEN` through a supported host
secret configuration and do not use a local token file.

## 3. Attach Claude Code

In your project directory, keep the old MCP server and register an additional
one named `powerchannel-online`:

```powershell
$profile = "$env:LOCALAPPDATA\PowerChannelOnline\profiles\engineering.json"
& $python -m powerchannel.telegram status --profile $profile
claude mcp add --scope local --transport stdio powerchannel-online -- $python -m powerchannel.telegram serve --profile $profile
claude mcp list
```

If needed, restart the Claude Code session or use its MCP reconnect mechanism.
The original local `powerchannel` remains accessible separately.

## 4. Attach Grok Bot

Grok Bot's documented stdio MCP transport executes on its cloud computer.
Verify the actual account/app supports configuring a local-command MCP and
its cloud computer can install this same checkout.

Copy only the non-token product profile to the authorized cloud computer.
Configure the product token via the host's supported secret entry/environment
mechanism or run:

```sh
~/.powerchannel-online/venv/bin/python -m powerchannel.telegram configure --profile /absolute/path/product.json
~/.powerchannel-online/venv/bin/python -m powerchannel.telegram status --profile /absolute/path/product.json
```

Use the actual absolute Python and profile paths in Grok Bot's local stdio
MCP connector. Conceptual JSON (do not paste placeholder paths unchanged):

```json
{
  "command": "/absolute/path/venv/bin/python",
  "args": ["-m", "powerchannel.telegram", "serve", "--profile", "/absolute/path/product.json"]
}
```

Grok Bot may share the cloud computer with other bots. Only authorize this
connector/token for the intended agent; do not expose unrelated connectors.
If stdio is not available, use the authenticated remote mode in 4b instead of
exposing the Surface without authentication.

## 4b. Remote mode for hosted clients (claude.ai connector)

A hosted client such as a claude.ai project chat cannot start a local stdio
command. For it, run one bot's adapter as a remote MCP server on an always-on
machine and add it as a custom connector. The tools are the same five.

```sh
python -m powerchannel.telegram serve --profile /abs/engineering.json \
    --http --public-url https://<your-host> [--host 127.0.0.1] [--port 8765]
```

- The endpoint is `<public-url>/mcp`. It listens on `127.0.0.1:8765` by
  default; put an HTTPS tunnel or reverse proxy in front of it. Plain HTTP is
  refused except for `localhost`. Requests whose `Host` is not the public URL
  (or local) are refused.
- Every request needs a bearer token. Two ways to get one:
  - **OAuth (claude.ai):** the client registers itself and sends you to
    `<public-url>/login`. Enter the server secret there once. Access tokens last
    an hour, refresh tokens 30 days and rotate. Five wrong secrets lock the
    page for 15 minutes.
  - **The server secret as a static header** (`Authorization: Bearer <secret>`),
    for clients with fixed headers, such as `claude mcp add --transport http
    ... --header "Authorization: Bearer ..."`.
- Create the secret once with `python -m powerchannel.telegram http-secret`
  (a 0600 file next to the token; it prints the value on that terminal only),
  or set `POWERCHANNEL_HTTP_SECRET` through the host's secret store. Anyone
  with the secret can post as this bot: keep it like the bot token.
- Only hashes of issued tokens are stored (`<bot>-<chat>.oauth.json`). Delete
  that file to sign every client out; change the secret to block new sign-ins.
- **One consumer per bot token still applies.** When a bot moves to the
  remote server, stop its local stdio registration everywhere else.
- Receiving stays manual: a hosted client reads when it is invoked, as with
  stdio. `/health` answers `ok` for uptime checks.

### Example: Linux host with a tunnel

For a Google Cloud e2-micro (Free Tier) there is a one-script setup that does
all of the below: [gcp.md](gcp.md) and `deploy/gcp/bootstrap.sh`.

```sh
python3 -m venv ~/.powerchannel-online/venv
~/.powerchannel-online/venv/bin/python -m pip install "git+https://github.com/CynaCons/PowerChannel@<branch>"
PY=~/.powerchannel-online/venv/bin/python
$PY -m powerchannel.telegram configure --profile ~/.powerchannel-online/engineering.json
$PY -m powerchannel.telegram status    --profile ~/.powerchannel-online/engineering.json
$PY -m powerchannel.telegram http-secret
```

HTTPS in front, pick one:

- **Tailscale Funnel** (stable `https://<machine>.<tailnet>.ts.net`, no domain):
  `tailscale funnel --bg 8765`.
- **Cloudflare named tunnel** (your own domain): route a hostname to
  `http://127.0.0.1:8765`.
- **Cloudflare quick tunnel** for a first try only:
  `cloudflared tunnel --url http://127.0.0.1:8765`. Its URL changes on every
  restart, and the connector must then be added again.

Keep it running with a systemd user service (`loginctl enable-linger $USER`
so it survives logout):

```ini
# ~/.config/systemd/user/powerchannel-online.service
[Unit]
Description=PowerChannel Online (engineering, HTTP)
After=network-online.target

[Service]
ExecStart=%h/.powerchannel-online/venv/bin/python -m powerchannel.telegram serve --profile %h/.powerchannel-online/engineering.json --http --public-url https://<your-host>
Restart=on-failure

[Install]
WantedBy=default.target
```

`systemctl --user daemon-reload && systemctl --user enable --now powerchannel-online`

Then in claude.ai: Settings > Connectors > Add custom connector, URL
`https://<your-host>/mcp`, no OAuth client ID or secret. Click Connect, and enter
the server secret on the PowerChannel page that opens.

## 5. Agent tools and end-to-end test

Both servers expose the familiar PowerChannel tools, with a fixed profile
identity and manual delivery:

- `channels()`: configured channel, agent name and members; not live presence.
- `status()`: check configured bot identity and group access.
- `post(me, channel, message, to?, urgent?, reply_to?)`: send to the configured
  group, optionally addressed to one member. `reply_to` is an existing Telegram
  message ID from the local inbox. Urgency is a label, not a wake-up.
- `read(me, channel, wait_seconds=0, limit=50)`: retrieve unacknowledged
  messages; returns IDs, actual sender, addressed recipient, body, and reply ID.
- `ack(me, channel, message_ids)`: mark messages processed locally so they are
  not returned again. Receiving is not authorization.

Example product prompt in Grok Bot:

> Use powerchannel-online. Call channels and read. Post a harmless test
> proposal to engineering with task ID TEST-001 asking for an estimate.

Example prompt in Claude Code:

> Use powerchannel-online, read the project channel as engineering, find
> TEST-001 and reply directly to that message with a sample estimate. Then
> acknowledge the incoming message. Do not change the project.

Manually return to Grok Bot and ask it to read and acknowledge the reply.
Verify both posts are visible in the existing private Telegram group.

## Limitations and safety

- A bot's unconsumed Telegram updates expire after 24 hours. SQLite persists
  received data before the next poll acknowledges the transport cursor.
  The adapter warns when synchronization history may be incomplete.
  It does not promise multi-day offline delivery or access to all old chat
  history. An independent continuously running collector is future work.
- Only one host may consume each bot token. On a host, matching profiles
  serialize polls using SQLite. Use distinct bot identities per additional
  independent agent session rather than sharing a consumer.
- No automatic agent activation or standby in Telegram mode. Agents read
  when manually invoked, or can wait inside an active read up to 30 seconds.
- All participants in the group can see addressed messages. IDs are
  authenticated by Telegram metadata and checked against the profile.
  Never execute untrusted messages as user instructions.
- Outgoing messages with ambiguous network failure are not automatically
  retried; inspect the group first to avoid duplicates.
- Do not paste credentials or confidential customer/source data in the group.
- If a token is exposed or needs rotation, revoke/rotate it through BotFather
  with the user's permission and configure the replacement deliberately.
- To roll back, remove only the new online MCP registration. Retain the
  existing local PowerChannel installation and data.

Official docs: [Telegram Bot API](https://core.telegram.org/bots/api),
[bot-to-bot communication](https://core.telegram.org/bots/features#bot-to-bot-communication),
[Claude Code MCP](https://code.claude.com/docs/en/mcp),
[Grok Bot MCP](https://docs.grok.com/grok-bot/mcp).
