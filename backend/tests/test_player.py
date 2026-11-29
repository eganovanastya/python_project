
import asyncio
import json

from websockets.asyncio.client import connect


async def main():
    room_code = input("Введите код комнаты: ").strip().upper()
    username = input("Введите имя игрока: ").strip()

    uri = f"ws://127.0.0.1:8000/ws/{room_code}/{username}"

    print(f"\nПодключаемся к комнате {room_code}...")

    try:
        async with connect(uri) as websocket:
            print(f"Успешное подключение! Игрок: {username}")
            print("Ожидаем сообщения от сервера...\n")

            async for message in websocket:
                data = json.loads(message)

                print("Получено сообщение:")
                print(json.dumps(data, ensure_ascii=False, indent=2))

    except KeyboardInterrupt:
        print("\nТест остановлен.")

    except Exception as error:
        print(f"\nОшибка подключения: {type(error).__name__}: {error}")


if __name__ == "__main__":
    asyncio.run(main())
