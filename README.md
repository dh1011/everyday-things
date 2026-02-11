# everyday-things

A TikTok-style image viewer that uses AI to surface the everyday things we overlook.

GPT-5 generates a list of commonly ignored aspects of daily life — textures, sounds, micro-moments, silent infrastructure — then Unsplash supplies beautiful portrait photos for each. The result is a full-screen, swipeable visual experience that makes you pause and notice.

## How it works

1. Enter your OpenAI and Unsplash API keys (stored in browser localStorage, verified before saving)
2. Click **Generate** — GPT-5 produces 15 overlooked everyday things with poetic descriptions
3. Photos are fetched from Unsplash, resized to 1080x1920 portrait format
4. Scroll through a full-screen, snap-scrolling viewer with text overlays

## Setup

```bash
git clone https://github.com/dh1011/everyday-things.git
cd everyday-things
pip install -r requirements.txt
python app.py
```

Open `http://localhost:5000` and enter your API keys when prompted.

### API keys needed

| Key | Where to get it |
|-----|----------------|
| OpenAI API Key | https://platform.openai.com/api-keys |
| Unsplash Access Key | https://unsplash.com/developers |

## Tech stack

- **Backend**: Python + Flask
- **AI**: OpenAI GPT-5 (Responses API)
- **Images**: Unsplash API
- **Image processing**: Pillow (cover-crop to 9:16 portrait)
- **Frontend**: Vanilla HTML/CSS/JS with CSS `scroll-snap`

## Development

```bash
# Run tests
pytest

# Run linter
ruff check .

# Run security scan
bandit -c pyproject.toml -r app.py

# Run all pre-commit hooks
pre-commit run --all-files
```

## License

MIT
