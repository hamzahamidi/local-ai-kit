# Localization voiceover recipe

Generate localized WAV files from text supplied in a UTF-8 JSON manifest. The recipe uses the installed [pinned VoxCPM2 and MLX Audio environment](../speech.md). It reads translations you provide and uses the text to infer the spoken language.

```sh
mkdir -p .local/localization
./scripts/ai-kit run localization \
  --input tests/fixtures/localization-voiceovers.json \
  --output-dir .local/localization/dialogue
```

The [example manifest](../../tests/fixtures/localization-voiceovers.json) contains two dialogue lines with English, French, Arabic, German and Spanish translations. The minimal format is:

```json
{
  "version": 1,
  "seed": 42,
  "voices": {
    "en": "A clear and friendly adult voice.",
    "fr": "Une voix adulte, claire et chaleureuse."
  },
  "lines": [
    {
      "id": "ready",
      "translations": {
        "en": "I am ready.",
        "fr": "Je suis prêt."
      }
    }
  ]
}
```

* Supported locales are `en`, `fr`, `ar`, `de`, and `es`. Every line must provide the same selected locales.
* Line IDs must be unique and use 1 to 64 lowercase letters, digits, underscores, or hyphens. The first character must be a letter or digit.
* Each translation can contain up to 1,000 characters. Voice descriptions are optional and can contain up to 300 characters. The seed defaults to 42.

The recipe validates the entire manifest before starting. It writes one validated 48 kHz mono PCM WAV per translation, such as `fr/ready.wav`. The completed bundle includes `voiceovers.json` with relative paths, the seed, and the model revision. The index omits spoken text and voice descriptions.

Choose a new output directory. If a clip fails, completed WAVs remain available and the final index is absent. To retry the batch, choose a fresh output directory. Give the generated dialogue a listening review before shipping, especially for pronunciation and consistent delivery. [Offline verification](../../benchmarks/localization-apple-silicon.md)
