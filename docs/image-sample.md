# What a Workers AI image actually looks like

`tests/fixtures/flux-1-schnell-1024-steps4.jpg` is a real image from the path
KEMET uses in production, kept so a later change can be compared against it.

- Provider: Cloudflare Workers AI
- Model: `@cf/black-forest-labs/flux-1-schnell`
- Request: `{"prompt": "...", "steps": 4}`, the same body `app/image_gen.py` sends
- Result: 1024x1024 JPEG, 435,233 bytes
- Charged: `cf-ai-neurons: 172.80` for the one image
- Measured: 2026-12-09, by a direct call with the production credentials

The prompt was "a calm Nile sunset over Cairo with feluccas on the water, warm
light, photographic". The image is a real picture of feluccas at sunset, not a
grey box or a broken decode, so it is a fair reference for what "working" looks
like.
