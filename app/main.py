from __future__ import annotations

import logging

from app.bot import ConstanceCalorieBot

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)


def main() -> None:
    bot = ConstanceCalorieBot()
    bot.run_polling()


if __name__ == "__main__":
    main()
