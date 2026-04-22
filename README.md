# Telegram STT Bot

Production-grade MVP Telegram speech-to-text bot that receives Telegram voice messages and audio files, transcribes them locally with `faster-whisper`, and replies with clean text. The bot uses long polling, aiogram v3, SQLite chat settings, a bounded asyncio queue, structured JSON logging, and systemd for supervision.

## Architecture

The runtime is a single Python process designed around clear boundaries:

- Bot layer: aiogram routers, command handlers, Telegram update handling, and thin dispatch into services.
- Intake services: message validation, chat-mode checks, Telegram file download, queue admission, and clean user-facing errors.
- Queue layer: bounded `asyncio.Queue` with atomic admission, backpressure, FIFO behavior, and per-user limits.
- Worker layer: one or more worker coroutines that reuse one loaded faster-whisper model.
- Storage layer: SQLite repository for group and supergroup enablement.
- Operations layer: JSON logs, systemd restart, temp-file cleanup, and explicit timeouts.

The MVP does not require Redis, webhooks, Docker, cloud STT, or external speech APIs. The internal abstractions keep those future changes isolated.

## Project Structure

```text
tg-stt-bot/
|-- app/
|   |-- __init__.py
|   |-- main.py
|   |-- config.py
|   |-- logging_setup.py
|   |-- bot/
|   |   |-- __init__.py
|   |   |-- handlers.py
|   |   |-- commands.py
|   |   |-- middlewares.py
|   |   `-- formatters.py
|   |-- services/
|   |   |-- __init__.py
|   |   |-- telegram_files.py
|   |   |-- transcription_service.py
|   |   |-- queue_service.py
|   |   |-- settings_service.py
|   |   `-- cleanup_service.py
|   |-- stt/
|   |   |-- __init__.py
|   |   |-- model.py
|   |   |-- worker.py
|   |   `-- schemas.py
|   |-- storage/
|   |   |-- __init__.py
|   |   |-- db.py
|   |   |-- models.py
|   |   `-- repositories.py
|   `-- utils/
|       |-- __init__.py
|       |-- ids.py
|       |-- text.py
|       `-- time.py
|-- deploy/
|   |-- tg-stt-bot.service
|   `-- install.sh
|-- tests/
|   |-- test_commands.py
|   |-- test_group_settings.py
|   |-- test_queue_behavior.py
|   |-- test_transcription_service.py
|   |-- test_cleanup_service.py
|   `-- test_formatters.py
|-- requirements.txt
|-- .env.example
`-- README.md
```

## Supported Messages

- `voice`
- `audio`

Private chats are always enabled. Groups and supergroups are disabled by default. Chat admins can enable transcription with `/on` and disable it with `/off`. Unsupported message types produce a temporary warning only in private chats and are ignored silently in groups.

## Commands

- `/start` shows a short intro.
- `/help` shows usage.
- `/on` enables transcription in the current group or supergroup.
- `/off` disables transcription in the current group or supergroup.
- `/status` shows whether transcription is enabled.
- `/ping` replies with `pong`.

## Configuration

Create `.env` from `.env.example` and set `BOT_TOKEN`.

| Variable | Default | Description |
| --- | --- | --- |
| `BOT_TOKEN` | empty | Telegram bot token. Required. |
| `BOT_MODE` | `polling` | Runtime mode. MVP supports polling only. |
| `STT_MODEL` | `small` | faster-whisper model name or local model path. |
| `STT_DEVICE` | `cpu` | CTranslate2 device, such as `cpu` or `cuda`. |
| `STT_COMPUTE_TYPE` | `int8` | CTranslate2 compute type. |
| `STT_LANGUAGE` | `auto` | Reserved transcription language setting. Runtime currently forces Russian for clips under 30 seconds and uses auto-detection for longer audio. |
| `VAD_ENABLED` | `true` | Enables faster-whisper VAD filtering. |
| `VAD_MIN_SILENCE_MS` | `500` | VAD minimum silence duration. |
| `STT_BEAM_SIZE` | `1` | Beam size; `1` is fastest. |
| `STT_CONDITION_ON_PREVIOUS_TEXT` | `false` | Disables context carry-over for independent short messages. |
| `MAX_AUDIO_DURATION_SECONDS` | `180` | Reject longer messages before download/transcription. |
| `MAX_FILE_SIZE_MB` | `20` | Reject larger files. |
| `QUEUE_MAXSIZE` | `100` | Maximum internal queue depth. |
| `MAX_CONCURRENT_TRANSCRIPTIONS` | `1` | Worker coroutine count. |
| `DOWNLOAD_TIMEOUT_SECONDS` | `30` | Telegram file download timeout. |
| `TRANSCRIPTION_TIMEOUT_SECONDS` | `120` | Local transcription timeout. |
| `SEND_MESSAGE_TIMEOUT_SECONDS` | `15` | Telegram send timeout. |
| `TEMP_DIR` | `/opt/tg-stt-bot/tmp` | Temporary audio file directory. |
| `SQLITE_PATH` | `/opt/tg-stt-bot/data/bot.db` | SQLite database path. |
| `LOG_LEVEL` | `INFO` | Python log level. |
| `TELEGRAM_LOCAL_API_URL` | empty | Optional local Telegram Bot API base URL. |
| `REDIS_URL` | empty | Reserved optional setting; Redis is not required by this MVP. |

## Local Run

```bash
python3.11 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
cp .env.example .env
editor .env
python -m app.main
```

## VPS Deployment

On Ubuntu 22.04 or 24.04, install Python 3.11+ and venv support if needed:

```bash
sudo apt-get update
sudo apt-get install -y python3.11 python3.11-venv
```

Run the installer from the project root:

```bash
sudo BOT_TOKEN="123456:telegram-token" bash deploy/install.sh
```

The installer creates the `tgstt` user, copies files to `/opt/tg-stt-bot`, creates a virtual environment, installs dependencies, installs the systemd unit, enables the service, and starts or restarts it.

## systemd

```bash
sudo systemctl status tg-stt-bot
sudo journalctl -u tg-stt-bot -f
sudo systemctl restart tg-stt-bot
sudo systemctl stop tg-stt-bot
```

## CPU and GPU Notes

The default configuration targets CPU inference with `STT_MODEL=small`, `STT_DEVICE=cpu`, and `STT_COMPUTE_TYPE=int8`. This is the most portable setup for a small VPS. For NVIDIA GPUs, install a CUDA-compatible CTranslate2 runtime environment and set `STT_DEVICE=cuda` with an appropriate compute type such as `float16`.

`faster-whisper` uses PyAV for decoding and does not inherently require a separately installed system FFmpeg binary for the basic decoding path used here. Some production images may still need OS media libraries or build tooling depending on platform, Python version, and wheel availability.

## Operational Behavior

- The model loads once during startup.
- Transcripts are never logged by default.
- Temporary files are deleted after success, failure, timeout, or cancellation.
- Stale files are cleaned on startup.
- Queue admission is atomic and rejects overload cleanly.
- Each user may have at most one active and one queued transcription.

## Troubleshooting

- If the service exits immediately, check `BOT_TOKEN` in `/opt/tg-stt-bot/.env`.
- If model loading is slow on first boot, verify network access for the initial Hugging Face model download or use a local model path.
- If the VPS is overloaded, reduce `STT_MODEL`, keep `STT_BEAM_SIZE=1`, or keep `MAX_CONCURRENT_TRANSCRIPTIONS=1`.
- If Telegram downloads fail, inspect `journalctl -u tg-stt-bot -f` for timeout or Bot API errors.

## Tests

```bash
pytest
```
