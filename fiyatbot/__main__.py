"""amazon.de fiyat hatalarını bulur, Telegram'dan bildirir."""
import argparse
import logging
import sys

from .bot import Bot, run
from .config import Config
from .http import ApiError
from .keepa import Keepa
from .mydealz import Mydealz
from .store import Store
from .telegram import Telegram
from .translate import Translator


def main() -> int:
    parser = argparse.ArgumentParser(prog="fiyatbot", description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--test", action="store_true", help="anahtarları dene, deneme mesajı gönder")
    mode.add_argument("--once", action="store_true", help="tek tarama yapıp çık")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        config = Config.from_env()
        translator = Translator(config.gemini_key, config.gemini_model) if config.gemini_key else None
        # Denemede bütün ilanlar "yeni" sayılır; çeviri hakkını harcama.
        sources = [Mydealz(config, f.strip(), None if args.test else translator)
                   for f in config.feeds.split(",") if f.strip()]
        sources += [Keepa(config)] if config.keepa_key else []
        telegram = Telegram(config.telegram_token, config.telegram_chat_id)
        if args.test:
            for source in sources:
                found = source.finds(lambda id, price: True)
                texts = [f.text for f in found if f.text]
                print(f"{source.name} tamam, şu an {len(texts)} fırsat "
                      f"({sum('  ·  %' in t for t in texts)} indirim oranlı).")
            if translator:
                sample = translator.summarize("Kopfhörer für 20€", "Mit Prime. Gutschein: TEST10")
                print("Gemini tamam:", sample)
            else:
                print("Gemini kapalı, ilanlar Almanca gelir (GEMINI_KEY yok).")
            for feed in config.feeds.split(","):
                if sample := Mydealz(config, feed.strip(), translator).sample():
                    telegram.send("🧪 <i>Deneme mesajı</i>\n\n" + sample)
                    print("Örnek ilan:", sample)
                    break
            telegram.send("✅ Fiyat botu bağlandı.")
            print("Telegram tamam, mesaj gönderildi.")
            return 0
        store = Store(config.db_path)
        bots = [Bot(source, store, telegram) for source in sources]
        if not args.once:
            run(bots, config.scan_minutes)
        failed = False
        for bot in bots:
            try:
                bot.scan()
            except ApiError as exc:
                failed = True
                print(f"Hata: {exc}", file=sys.stderr)
        return int(failed)
    except (ValueError, ApiError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
