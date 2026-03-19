import socket
import threading


clients = {}  # имя_клиента -> сокет
clients_lock = threading.Lock()


def transform_text(text):
    result = ""

    for ch in text:
        # Русские буквы
        if ('А' <= ch <= 'Я') or ('а' <= ch <= 'я') or ch in ['Ё', 'ё']:
            result += ch + ch.lower()

        # Английские буквы
        elif ('A' <= ch <= 'Z') or ('a' <= ch <= 'z'):
            result += ch + ch.upper()

        # Остальные символы
        else:
            result += ch + ch

    return result


def send_to_client(client_socket, message):
    client_socket.sendall((message + "\n").encode("utf-8"))


def send_user_list():
    with clients_lock:
        usernames = list(clients.keys())
        user_list_message = "USERS|" + ",".join(usernames)

        for sock in clients.values():
            try:
                send_to_client(sock, user_list_message)
            except:
                pass


def send_to_selected_users(sender_name, recipients, text):
    delivered_sockets = []

    with clients_lock:
        for recipient in recipients:
            recipient = recipient.strip()
            if recipient in clients and recipient != sender_name:
                delivered_sockets.append(clients[recipient])

    for sock in delivered_sockets:
        try:
            send_to_client(sock, f"FROM|{sender_name}|{text}")
        except:
            pass

    if "<@>" in text:
        text_to_transform = text.split("<@>", 1)[1]
        transformed = transform_text(text_to_transform)

        for sock in delivered_sockets:
            try:
                send_to_client(sock, f"TRANSFORM|{sender_name}|{transformed}")
            except:
                pass


def send_to_all_users(sender_name, text):
    delivered_sockets = []

    with clients_lock:
        for name, sock in clients.items():
            if name != sender_name:
                delivered_sockets.append(sock)

    for sock in delivered_sockets:
        try:
            send_to_client(sock, f"FROM|{sender_name}|{text}")
        except:
            pass

    if "<@>" in text:
        text_to_transform = text.split("<@>", 1)[1]
        transformed = transform_text(text_to_transform)

        for sock in delivered_sockets:
            try:
                send_to_client(sock, f"TRANSFORM|{sender_name}|{transformed}")
            except:
                pass


def remove_client_by_socket(client_socket):
    removed_name = None

    with clients_lock:
        for name, sock in list(clients.items()):
            if sock == client_socket:
                removed_name = name
                del clients[name]
                break

    if removed_name:
        print(f"[ОТКЛЮЧЕНИЕ] Клиент {removed_name} отключился.")

    send_user_list()


def handle_client(client_socket, client_address):
    client_name = None
    buffer = ""

    try:
        # Сначала ожидаем имя клиента
        while "\n" not in buffer:
            data = client_socket.recv(4096)
            if not data:
                client_socket.close()
                return
            buffer += data.decode("utf-8")

        first_message, buffer = buffer.split("\n", 1)
        first_message = first_message.strip()

        if not first_message.startswith("NAME|"):
            send_to_client(client_socket, "ERROR|Сначала нужно отправить имя.")
            client_socket.close()
            return

        client_name = first_message.split("|", 1)[1].strip()

        if not client_name:
            send_to_client(client_socket, "ERROR|Имя не может быть пустым.")
            client_socket.close()
            return

        with clients_lock:
            if client_name in clients:
                send_to_client(client_socket, "ERROR|Это имя уже занято.")
                client_socket.close()
                return

            clients[client_name] = client_socket

        print(f"[ПОДКЛЮЧЕНИЕ] {client_name} подключился с адреса {client_address}.")
        send_to_client(client_socket, f"INFO|Вы подключены как {client_name}")
        send_user_list()

        while True:
            if "\n" not in buffer:
                data = client_socket.recv(4096)

                if not data:
                    break

                buffer += data.decode("utf-8")

            while "\n" in buffer:
                message, buffer = buffer.split("\n", 1)
                message = message.strip()

                if not message:
                    continue

                if message == "LIST":
                    with clients_lock:
                        usernames = list(clients.keys())
                    send_to_client(client_socket, "USERS|" + ",".join(usernames))

                elif message.startswith("MSG|"):
                    parts = message.split("|", 2)

                    if len(parts) < 3:
                        send_to_client(client_socket, "ERROR|Неверный формат группового сообщения.")
                        continue

                    recipients_raw = parts[1]
                    text = parts[2].strip()

                    recipients = [name.strip() for name in recipients_raw.split(",") if name.strip()]

                    if not recipients:
                        send_to_client(client_socket, "ERROR|Список получателей пуст.")
                        continue

                    if not text:
                        send_to_client(client_socket, "ERROR|Текст сообщения пуст.")
                        continue

                    print(f"[ГРУППОВОЙ ЧАТ] От {client_name} для {recipients}: {text}")
                    send_to_selected_users(client_name, recipients, text)

                elif message.startswith("ALL|"):
                    parts = message.split("|", 1)

                    if len(parts) < 2:
                        send_to_client(client_socket, "ERROR|Неверный формат общего сообщения.")
                        continue

                    text = parts[1].strip()

                    if not text:
                        send_to_client(client_socket, "ERROR|Текст общего сообщения пуст.")
                        continue

                    print(f"[ОБЩИЙ ЧАТ] От {client_name}: {text}")
                    send_to_all_users(client_name, text)

                else:
                    send_to_client(client_socket, "ERROR|Неизвестная команда.")

    except ConnectionResetError:
        print(f"[ОШИБКА] Соединение с клиентом {client_name or client_address} разорвано.")
    except Exception as e:
        print(f"[ОШИБКА] Ошибка при работе с клиентом {client_name or client_address}: {e}")
    finally:
        remove_client_by_socket(client_socket)
        try:
            client_socket.close()
        except:
            pass


def main():
    try:
        port = int(input("Введите TCP-порт сервера: "))
    except ValueError:
        print("Ошибка: порт должен быть целым числом.")
        return

    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        server_socket.bind(("0.0.0.0", port))
    except OSError:
        print("Ошибка: не удалось занять указанный порт. Возможно, он уже используется.")
        return

    server_socket.listen()
    print(f"[ЗАПУСК] Сервер запущен и слушает порт {port}...")

    try:
        while True:
            client_socket, client_address = server_socket.accept()

            client_thread = threading.Thread(
                target=handle_client,
                args=(client_socket, client_address),
                daemon=True
            )
            client_thread.start()

    except KeyboardInterrupt:
        print("\n[ОСТАНОВКА] Сервер остановлен вручную.")
    finally:
        with clients_lock:
            for sock in clients.values():
                try:
                    sock.close()
                except:
                    pass
            clients.clear()

        server_socket.close()


if __name__ == "__main__":
    main()