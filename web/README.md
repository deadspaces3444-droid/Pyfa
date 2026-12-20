# Pyfa Web prototype by SomRa

This is the prototype entry point. It opens the functional browser client in `../web_client/`.

## Run locally

From the repository root:

```sh
python web_client/server.py --host 127.0.0.1 --port 8080
```

Then open `http://127.0.0.1:8080/`. The browser client provides an EFT library, an SDE-backed type catalog, and a battle-report viewer. The combat insight cards derive damage concentration and final-blow counts from the imported killmails; they do not invent fleet sides, wins, or fits.

## Credits and licensing

Created by **SomRa**. The standalone web client is MIT licensed; see [`../web_client/LICENSE-MIT`](../web_client/LICENSE-MIT) and [`CREDITS.md`](CREDITS.md). The original desktop Pyfa remains GPL-3.0-or-later. EVE Online and its marks belong to CCP hf; this project is unofficial and is not affiliated with CCP.
