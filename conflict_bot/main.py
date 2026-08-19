from __future__ import annotations

import logging

from .config import Settings
from .telegram import Bot


def main() -> None:
    settings = Settings.from_env()
    logging.basicConfig(level=settings.log_level, format="%(levelname)s %(name)s: %(message)s")
    Bot(settings).application(settings.telegram_bot_token).run_polling()


if __name__ == "__main__":
    main()
