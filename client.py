import socket
import threading


current_users = []
current_group = []
chat_mode = "common"  # common или group


def receive_messages(client_socket):
    global current_users

    buffer = ""

    while True:
        try:
            data = client_socket.recv(4096)

            if not data:
                print("\nСоединение с сервером закрыто.")
                break

            buffer += data.decode("utf-8")

            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.strip()

                if not line:
                    continue

                if line.startswith("USERS|"):
                    users_data = line.split("|", 1)[1].strip()
                    current_users = [u for u in users_data.split(",") if u]

                    print("\n[СПИСОК ПОЛЬЗОВАТЕЛЕЙ]")
                    for user in current_users:
                        print("-", user)

                elif line.startswith("FROM|"):
                    parts = line.split("|", 2)
                    if len(parts) == 3:
                        sender = parts[1]
                        text = parts[2]
                        print(f"\n[СООБЩЕНИЕ ОТ {sender}] {text}")

                elif line.startswith("TRANSFORM|"):
                    parts = line.split("|", 2)
                    if len(parts) == 3:
                        sender = parts[1]
                        transformed = parts[2]
                        print(f"\n[ОБРАБОТКА ОТ {sender}] {transformed}")

                elif line.startswith("INFO|"):
                    print("\n" + line.split("|", 1)[1])

                elif line.startswith("ERROR|"):
                    print("\nОшибка:", line.split("|", 1)[1])

                else:
                    print("\n" + line)

        except ConnectionResetError:
            print("\nСоединение с сервером было разорвано.")
            break
        except Exception as e:
            print(f"\nОшибка при получении сообщения: {e}")
            break


def choose_group():
    global current_group

    print("\nВведите имена клиентов через запятую.")
    print("Например: Olga,Anna")
    group_input = input("Новая группа: ").strip()

    if not group_input:
        current_group = []
        print("Группа очищена.")
        return

    current_group = [name.strip() for name in group_input.split(",") if name.strip()]
    print("Текущая группа:", ", ".join(current_group))


def main():
    global current_group, chat_mode

    server_ip = input("Введите IP-адрес сервера: ").strip()

    try:
        server_port = int(input("Введите TCP-порт сервера: "))
    except ValueError:
        print("Ошибка: порт должен быть целым числом.")
        return

    client_name = input("Введите ваше имя: ").strip()

    if not client_name:
        print("Ошибка: имя не может быть пустым.")
        return

    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        client_socket.connect((server_ip, server_port))
    except Exception:
        print("Ошибка: не удалось подключиться к серверу.")
        return

    try:
        client_socket.sendall(f"NAME|{client_name}\n".encode("utf-8"))
    except Exception:
        print("Ошибка: не удалось отправить имя серверу.")
        client_socket.close()
        return

    receive_thread = threading.Thread(
        target=receive_messages,
        args=(client_socket,),
        daemon=True
    )
    receive_thread.start()

    print("\nКоманды:")
    print("/list       - запросить список пользователей")
    print("/group      - выбрать группу получателей")
    print("/common     - переключиться в общий чат")
    print("/groupmode  - переключиться в режим группового чата")
    print("/show       - показать текущий режим и текущую группу")
    print("/exit       - выйти")
    print("Любой другой текст будет отправлен в соответствии с текущим режимом.\n")

    try:
        while True:
            message = input("> ").strip()

            if not message:
                continue

            if message == "/exit":
                print("Отключение от сервера...")
                break

            elif message == "/list":
                client_socket.sendall("LIST\n".encode("utf-8"))

            elif message == "/group":
                choose_group()

            elif message == "/common":
                chat_mode = "common"
                print("Режим переключён: ОБЩИЙ ЧАТ")

            elif message == "/groupmode":
                if not current_group:
                    print("Сначала задайте группу командой /group")
                else:
                    chat_mode = "group"
                    print("Режим переключён: ГРУППОВОЙ ЧАТ")

            elif message == "/show":
                print("Текущий режим:", "ОБЩИЙ ЧАТ" if chat_mode == "common" else "ГРУППОВОЙ ЧАТ")

                if current_group:
                    print("Текущая группа:", ", ".join(current_group))
                else:
                    print("Группа пока не выбрана.")

            else:
                if chat_mode == "common":
                    payload = f"ALL|{message}\n"
                    client_socket.sendall(payload.encode("utf-8"))

                elif chat_mode == "group":
                    if not current_group:
                        print("Сначала выберите группу командой /group")
                        continue

                    recipients = ",".join(current_group)
                    payload = f"MSG|{recipients}|{message}\n"
                    client_socket.sendall(payload.encode("utf-8"))

    except KeyboardInterrupt:
        print("\nКлиент остановлен вручную.")
    except Exception as e:
        print(f"Ошибка при отправке сообщения: {e}")
    finally:
        client_socket.close()


if __name__ == "__main__":
    main()