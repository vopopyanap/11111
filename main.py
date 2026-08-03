import aiohttp
import asyncio
import random
import string
import logging
from datetime import datetime

# --- Настройки ---
OUTPUT_FILE = "output.txt"
MIN_DELAY = 0.15           # минимальная задержка между запросами (сек) – не более 8/сек
MAX_DELAY = 60.0           # максимальная задержка при rate limit

# --- Логирование ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger(__name__)

# --- Список User-Agent ---
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Windows NT 10.0; rv:109.0) Gecko/20100101 Firefox/118.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/119.0",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:109.0) Gecko/20100101 Firefox/118.0",
]

domains_cache = []

async def get_domains(session):
    global domains_cache
    if domains_cache:
        return domains_cache
    try:
        async with session.get("https://api.mail.tm/domains") as resp:
            if resp.status == 200:
                data = await resp.json()
                domains_cache = [d["domain"] for d in data.get("hydra:member", [])]
                logger.info(f"Получено доменов: {len(domains_cache)}")
                return domains_cache
    except Exception as e:
        logger.error(f"Ошибка получения доменов: {e}")
    return []

def generate_credentials(domains):
    domain = random.choice(domains)
    length = random.randint(8, 12)
    username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))
    pwd_len = random.randint(10, 14)
    chars = string.ascii_letters + string.digits + "!@#$%^&*"
    password = ''.join(random.choices(chars, k=pwd_len))
    return f"{username}@{domain}", password

async def register_account(session, address, password):
    url = "https://api.mail.tm/accounts"
    headers = {
        "Content-Type": "application/json",
        "User-Agent": random.choice(USER_AGENTS)
    }
    payload = {"address": address, "password": password}
    try:
        async with session.post(url, json=payload, headers=headers) as resp:
            return resp.status, await resp.json()
    except Exception as e:
        logger.error(f"Ошибка запроса: {e}")
        return None, None

async def save_account(address, password):
    with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
        f.write(f"{address}:{password}\n")

async def registration_loop():
    logger.info("🚀 Запуск регистратора почт mail.tm (скорость ~6.6 запросов/сек)")
    logger.info("Нажмите Ctrl+C для остановки")

    async with aiohttp.ClientSession() as session:
        domains = await get_domains(session)
        if not domains:
            logger.error("❌ Не удалось получить домены. Завершение.")
            return

        delay = MIN_DELAY
        count = 0

        while True:
            address, password = generate_credentials(domains)
            status, data = await register_account(session, address, password)

            if status == 201:
                await save_account(address, password)
                count += 1
                logger.info(f"✅ #{count} Зарегистрирована: {address}")
                delay = MIN_DELAY  # сбрасываем задержку
                # Ждём минимальную паузу, чтобы не превысить 8 запросов/сек
                await asyncio.sleep(MIN_DELAY)

            elif status == 422:
                logger.warning(f"⚠️ 422 для {address} – пробуем другой")
                await asyncio.sleep(MIN_DELAY)  # тоже ждём, чтобы соблюсти лимит

            elif status == 429:
                # Экспоненциальный рост при rate limit
                delay = min(delay * 2, MAX_DELAY) + random.uniform(0.5, 2.0)
                wait = delay * (1 + random.random())
                logger.warning(f"⏳ 429 Rate limit. Жду {wait:.1f} сек...")
                await asyncio.sleep(wait)

            else:
                logger.error(f"❌ Ошибка {status} для {address}: {data}")
                delay = min(delay * 1.5, MAX_DELAY) + random.uniform(0.5, 1.5)
                await asyncio.sleep(delay)
                if status is None:
                    await asyncio.sleep(5)

if __name__ == "__main__":
    try:
        asyncio.run(registration_loop())
    except KeyboardInterrupt:
        logger.info("⏹ Остановлено пользователем.")