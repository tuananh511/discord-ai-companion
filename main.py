import logging

from config.loader import load_config
from core.bot import build_bot


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
    config = load_config()
    bot = build_bot(config)
    bot.run(config.discord.bot_token)


if __name__ == "__main__":
    main()
