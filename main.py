import os
import sys
import json
from mcp.server.fastmcp import FastMCP
from apify_client import ApifyClient

# Инициализация FastMCP сервера
mcp = FastMCP("Instagram MCP Server")

# Получение токена
APIFY_TOKEN = os.getenv("APIFY_TOKEN")
if not APIFY_TOKEN:
    print("Error: APIFY_TOKEN environment variable is required", file=sys.stderr)
    sys.exit(1)

# Инициализация клиента Apify
apify_client = ApifyClient(APIFY_TOKEN)

# Файл базы знаний
KNOWLEDGE_BASE_FILE = 'knowledge_base.json'

# ID актора для Instagram
INSTAGRAM_ACTOR_ID = "gDfH5zdf6VUBoljuo"


def load_knowledge_base():
    """Загружает базу знаний из JSON файла"""
    if os.path.exists(KNOWLEDGE_BASE_FILE):
        with open(KNOWLEDGE_BASE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    # Если файла нет, создаём новую базу
    return {
        "last_id": 0,
        "profiles": []
    }


def save_knowledge_base(knowledge_base):
    """Сохраняет базу знаний в JSON файл"""
    with open(KNOWLEDGE_BASE_FILE, 'w', encoding='utf-8') as f:
        json.dump(knowledge_base, f, ensure_ascii=False, indent=2)


def add_profiles_to_knowledge_base(knowledge_base, new_profiles):
    """
    Добавляет новые профили в базу знаний
    new_profiles: список словарей с данными от Apify (каждый содержит related_profiles)
    """
    current_id = knowledge_base["last_id"]
    existing_urls = {p['url'] for p in knowledge_base["profiles"]}

    for item in new_profiles:
        # Получаем связанные профили из поля related_profiles
        related = item.get('related_profiles', [])
        for profile in related:
            # Формируем URL из username
            username = profile.get('username')
            if username:
                profile_url = f"https://www.instagram.com/{username}"
                # Проверяем на дубликаты
                if profile_url not in existing_urls:
                    current_id += 1
                    knowledge_base["profiles"].append({
                        "id": current_id,
                        "url": profile_url
                    })
                    existing_urls.add(profile_url)

    knowledge_base["last_id"] = current_id


@mcp.tool()
def get_all_profiles() -> str:
    """
    Возвращает все Instagram профили из базы знаний.
    """
    knowledge_base = load_knowledge_base()
    profiles = knowledge_base.get("profiles", [])

    if not profiles:
        return "База знаний пуста. Сначала добавьте профили с помощью add_instagram_profiles."

    result = f"Всего профилей в базе: {len(profiles)}\n\n"
    for profile in profiles:
        result += f"ID: {profile['id']} | {profile['url']}\n"

    return result


@mcp.tool()
def add_instagram_profiles(urls: list[str], max_profiles: int = 10) -> str:
    """
    Добавляет связанные Instagram профили в базу знаний.

    Args:
        urls: Список URL Instagram аккаунтов для анализа.
        max_profiles: Максимальное количество связанных профилей для поиска (по умолчанию 10).

    Пример urls:
        [
            "https://www.instagram.com/thebranding.ai",
            "https://www.instagram.com/theinsidersai"
        ]
    """
    print(f"[INFO] Starting analysis for {len(urls)} URLs", file=sys.stderr)

    # Загружаем текущую базу знаний
    knowledge_base = load_knowledge_base()
    start_id = knowledge_base["last_id"]
    start_count = len(knowledge_base["profiles"])

    # Подготавливаем input для Apify Actor
    run_input = {
        "urls": urls,
        "max_profiles": max_profiles,
        "proxyConfiguration": {"useApifyProxy": True},
    }

    try:
        # Запускаем Actor
        print(f"[INFO] Starting Apify actor {INSTAGRAM_ACTOR_ID}...", file=sys.stderr)
        run = apify_client.actor(INSTAGRAM_ACTOR_ID).call(run_input=run_input)
        print(f"[INFO] Actor finished. Processing results...", file=sys.stderr)

        # Получаем все результаты
        all_profiles = list(apify_client.dataset(run["defaultDatasetId"]).iterate_items())
        print(f"[INFO] Received {len(all_profiles)} items from Apify", file=sys.stderr)

        # Добавляем новые профили в базу знаний
        add_profiles_to_knowledge_base(knowledge_base, all_profiles)

        # Сохраняем обновлённую базу знаний
        save_knowledge_base(knowledge_base)

        new_profiles_count = len(knowledge_base["profiles"]) - start_count
        result = f"""✅ Knowledge base updated:

- Total profiles: {len(knowledge_base['profiles'])}
- New last_id: {knowledge_base['last_id']}
- Added new profiles: {new_profiles_count}
- File: {KNOWLEDGE_BASE_FILE}"""

        print(result, file=sys.stderr)
        return result

    except Exception as e:
        error_msg = f"❌ Error occurred: {str(e)}"
        print(error_msg, file=sys.stderr)
        return error_msg


@mcp.tool()
def get_profile_by_id(profile_id: int) -> str:
    """
    Возвращает Instagram профиль по его ID.

    Args:
        profile_id: ID профиля в базе знаний.
    """
    knowledge_base = load_knowledge_base()
    profiles = knowledge_base.get("profiles", [])

    for profile in profiles:
        if profile['id'] == profile_id:
            return f"ID: {profile['id']} | URL: {profile['url']}"

    return f"❌ Профиль с ID {profile_id} не найден."


@mcp.tool()
def search_profiles(keyword: str) -> str:
    """
    Ищет профили в базе знаний по ключевому слову в username.

    Args:
        keyword: Ключевое слово для поиска (часть username).
    """
    knowledge_base = load_knowledge_base()
    profiles = knowledge_base.get("profiles", [])

    keyword_lower = keyword.lower()
    matching_profiles = [
        p for p in profiles
        if keyword_lower in p['url'].lower()
    ]

    if not matching_profiles:
        return f"❌ Профили, содержащие '{keyword}', не найдены."

    result = f"Найдено профилей: {len(matching_profiles)}\n\n"
    for profile in matching_profiles:
        result += f"ID: {profile['id']} | {profile['url']}\n"

    return result


@mcp.tool()
def get_stats() -> str:
    """
    Возвращает статистику по базе знаний Instagram профилей.
    """
    knowledge_base = load_knowledge_base()
    profiles = knowledge_base.get("profiles", [])

    return f"""📊 Статистика базы знаний:

- Всего профилей: {len(profiles)}
- Последний ID: {knowledge_base['last_id']}
- Файл базы: {os.path.abspath(KNOWLEDGE_BASE_FILE)}
"""


if __name__ == "__main__":
    mcp.run()
