
name: Airport Crime Files

on:
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: airport-crime-production
  cancel-in-progress: false

jobs:
  research:
    runs-on: ubuntu-latest
    timeout-minutes: 90

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install dependencies
        run: |
          pip install requests feedparser groq edge-tts

      - name: Install FFmpeg
        run: |
          sudo apt-get update
          sudo apt-get install -y ffmpeg

      - name: Research real airport cases
        id: research
        run: python airport_research.py

      - name: Write documentary script
        id: writer
        env:
          GROQ_API_KEY: ${{ secrets.GROQ_API_KEY }}
        run: python airport_writer.py

      - name: Translate subtitles to Arabic
        id: translation
        env:
          GROQ_API_KEY: ${{ secrets.GROQ_API_KEY }}
        run: python airport_translate.py

      - name: Generate professional documentary voice
        id: voice
        if: ${{ !cancelled() && steps.writer.outcome == 'success' }}
        run: python airport_voice.py

      - name: Search documentary footage
        id: footage
        if: ${{ !cancelled() }}
        env:
          DVIDS_API_KEY: ${{ secrets.DVIDS_API_KEY }}
        run: python airport_footage.py

      - name: Save documentary production
        if: ${{ !cancelled() }}
        uses: actions/upload-artifact@v4
        with:
          name: airport-crime-production
          path: airport_output/
          if-no-files-found: error
          retention-days: 7

      - name: Production status report
        if: ${{ !cancelled() }}
        run: |
          echo "## Airport Crime Files" >> "$GITHUB_STEP_SUMMARY"
          echo "Research: ${{ steps.research.outcome }}" >> "$GITHUB_STEP_SUMMARY"
          echo "Script: ${{ steps.writer.outcome }}" >> "$GITHUB_STEP_SUMMARY"
          echo "Arabic translation: ${{ steps.translation.outcome }}" >> "$GITHUB_STEP_SUMMARY"
          echo "English voice: ${{ steps.voice.outcome }}" >> "$GITHUB_STEP_SUMMARY"
          echo "DVIDS footage: ${{ steps.footage.outcome }}" >> "$GITHUB_STEP_SUMMARY"
          echo "Manual review required" >> "$GITHUB_STEP_SUMMARY"
          echo "Automatic publishing disabled" >> "$GITHUB_STEP_SUMMARY"
