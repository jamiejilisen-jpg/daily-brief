# Daily Brief

An iPhone app with an AI-written daily news briefing you swipe through like short videos: each story has a photo or designed card, is read aloud by the iPhone's voice with live captions, and moves on by itself. About 3–4 minutes per topic. It covers **Markets & Economy**, **Geopolitics & World** and **Tech & Science**, built to be as neutral as possible.

## How it stays neutral

1. **Balanced inputs.** Each topic draws on RSS feeds from left, center and right-leaning outlets plus international ones (BBC, DW, France 24, Al Jazeera, SCMP…). See `backend/sources.py`.
2. **Cross-checking.** Claude groups articles about the same event, so it writes from several outlets' reporting instead of one.
3. **Strict writing rules** (`SYSTEM_PROMPT` in `backend/generate.py`): only facts the articles report, contested claims attributed, no loaded language, competing views stated in their supporters' own terms with equal space, and conflicts between outlets reported rather than resolved.
4. **Transparency in the app.** Every story shows its sources with lean labels, a left/center/right coverage bar, a note on how outlets framed it, and a **blindspot** flag when only one side of the spectrum covered it.

## Layout

```
backend/            Python job that builds the edition
  sources.py        feeds + approximate lean labels (edit freely)
  fetch.py          downloads and cleans RSS
  generate.py       Claude call per topic → docs/edition.json
  tests/            offline tests (no network or key needed)
docs/               published editions (served by GitHub Pages)
  edition.json      today's edition (currently SAMPLE data)
  editions/         last 30 days
ios/                SwiftUI app (iOS 17+)
  project.yml       XcodeGen spec
  DailyBrief/       app source
.github/workflows/daily-edition.yml   runs the job every morning
```

## Setup

### 1. Put the project on GitHub
Create a **public** repo (the app reads the edition without logging in), named `daily-brief`, and push this folder to it.

### 2. Add your Anthropic API key
Get a key at console.anthropic.com. In the repo, open **Settings → Secrets and variables → Actions → New repository secret**, name it `ANTHROPIC_API_KEY` and paste the key there. Never commit it to the code.

### 3. Turn on GitHub Pages
In **Settings → Pages**, choose **Deploy from a branch**, branch `main`, folder `/docs`. Your edition will be at
`https://<your-username>.github.io/daily-brief/edition.json`.

### 4. Generate the first edition
In the **Actions** tab, open **Daily edition** and click **Run workflow**. After that it runs every day at 10:17 UTC (edit the `cron` line to change the time).

### 5. Run the iPhone app (needs a Mac with Xcode 15 or later)
```bash
brew install xcodegen
```
```bash
cd ios && xcodegen && open DailyBrief.xcodeproj
```
The edition URL is set in `ios/DailyBrief/AppConfig.swift`. Select an iPhone simulator and press Run. To install on your own phone, choose your Apple ID team under **Signing & Capabilities**. Until the URL is set, the app shows the bundled sample edition.

## Natural voices (optional)

Without this, the app reads stories with the iPhone's built-in voice. With it, the daily job records each item with two presenters who take turns, and the app plays those recordings (falling back to the iPhone voice if a recording is missing). Audio is published with the website but never committed, so the repository stays small.

**One-time switch (required once the workflow publishes audio):** in **Settings → Pages**, set **Source** to **GitHub Actions**.

Settings go in **Settings → Secrets and variables → Actions**. *Variables* tab for plain settings, *Secrets* tab for keys.

**ElevenLabs** (most natural, about $1.20/day per language)
- Variable `TTS_PROVIDER` = `elevenlabs`
- Secret `ELEVENLABS_API_KEY` = your key (elevenlabs.io → Developers → API Keys)
- Variables `TTS_VOICE_A` and `TTS_VOICE_B` = two voice IDs from the ElevenLabs voice library (open a voice → "Copy voice ID"). ElevenLabs' old default voices expire at the end of 2026, so pick voices from the library.
- Optional variable `ELEVENLABS_MODEL` (default `eleven_multilingual_v2`)

**Google Cloud, Chirp 3 HD** (very natural, about $0.35/day per language)
- Variable `TTS_PROVIDER` = `google`
- Secret `GOOGLE_TTS_API_KEY` = an API key from a Google Cloud project with the Text-to-Speech API enabled and billing on (console → APIs & Services → Credentials → Create credentials → API key, restricted to the Cloud Text-to-Speech API). Alternatively `GOOGLE_TTS_CREDENTIALS` with a service-account JSON key, if your account allows key files.
- Optional variables `TTS_VOICE_A` / `TTS_VOICE_B` (default `en-US-Chirp3-HD-Kore` and `en-US-Chirp3-HD-Charon`)

Remove the `TTS_PROVIDER` variable to switch back to the iPhone voice.

## Photos

Every story looks for a photo in this order: the photo in the news feed, then the article's own preview photo, then (optional) an illustrative stock photo from Pexels, labeled "Illustrative photo" in the app. Topic intro pages use the photo of their first story. For stock photos, add a free key from pexels.com/api as the secret `PEXELS_API_KEY`. Without it, the rare story with no photo shows the designed card.

## Running the backend locally

```bash
cd backend && pip install -r requirements.txt
```
```bash
python generate.py --dry-run        # fetch feeds only: checks which feeds work, no AI cost
```
```bash
ANTHROPIC_API_KEY=... python generate.py --out ../docs
```
```bash
python -m pytest -q tests
```

Settings via environment variables: `DAILY_BRIEF_MODEL` (default `claude-sonnet-5-5`; `claude-opus-5-5` writes a little better at about twice the price), `DAILY_BRIEF_STORIES` (stories per topic, default 5).

## Cost

One Claude call per topic per day: roughly 15–25k input tokens and a few thousand output tokens each. With Claude Opus 5.5 that is typically **$0.30–$1 per day**. Setting `DAILY_BRIEF_MODEL=claude-sonnet-5-5` roughly halves that.

## Ideas for next steps
- Market snapshot (index levels, yields, oil) from a price data feed
- Morning push notification when the edition is ready
- Browse past editions (already saved under `docs/editions/`)
- More topics (national politics, health, climate) by adding feeds to `sources.py`
