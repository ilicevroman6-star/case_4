import os
import sys
from itertools import cycle
from typing import NoReturn
import platform
import utils
import navigation
import analysis
import search

def check_windows_environment() -> bool:
    """
    checking that code launched on Windows environment
    """
    if not utils.is_windows_os():
        print("This program only works on Windows")
        print(f"OS founded: {platform.system()} or 'unknown system'")
        return False

    return True

def display_windows_banner() -> None:
    """
    showing banner with information about Windows
    """
    current_drive = navigation.get_current_drive()
    os_version = platform.version()
    os_release = platform.release()
    print(f"OS: Windows {os_release} version {os_version}")
    print(f"Current Drive: {current_drive}")

def display_main_menu(current_path: str) -> None:
    """
    showing main catalogue for Windows
    """
    drives = navigation.list_available_drives()
    drives_str = ", ".join(drives) if drives else "no drives"

    print(f"Текущий путь: {current_path}")
    print(f"Доступные диски: {drives_str}")
    print("1. Показать содержимое папки")
    print("2. Полная статистика каталога")
    print("3. Поиск файлов")
    print("4. Анализ типов и атрибутов файлов")
    print("5. Навигация (папки и диски)")
    print("6. Специальные папки Windows")
    print("0. Выход")

def handle_windows_navigation(command: str, current_path: str) -> str:
    cmd = command.strip()

    if cmd == "1":
        ok, items = navigation.list_directory(current_path)
        if ok:
            navigation.format_directory_output(items)
        else:
            print("Невозможно прочитать папку.")

    elif cmd == "2":
        folder_name = input("Введите имя папки: ").strip()
        ok, new_path = navigation.move_down(current_path, folder_name)
        if ok:
            current_path = new_path
        else:
            print("Папка не найдена.")

    elif cmd == "3":
        current_path = navigation.move_up(current_path)

    elif cmd == "4":
        drives = navigation.list_available_drives()
        print("Доступные диски:", ", ".join(drives))
        drive = input("Введите диск: ").strip().upper()
        if drive in drives:
            current_path = drive + "\\"
        else:
            print("Такой диск недоступен.")

    else:
        print("Неизвестная команда навигации.")

    return current_path

def run_windows_command(command: str, current_path: str) -> str:
    match command.strip():
        case "1":
            ok, items = navigation.list_directory(current_path)
            if ok:
                navigation.format_directory_output(items)
            else:
                print("Невозможно открыть папку")

        case "5":
            print("1. Показать содержимое")
            print("2. Перейти в подпапку")
            print("3. Подняться на уровень вверх")
            print("4. Сменить диск")
            nav_cmd = input("Выберите действие навигации (1-4): ").strip()
            current_path = handle_windows_navigation(nav_cmd, current_path)

        case "6":
            special = navigation.get_windows_special_folders()
            keys = list(special.keys())

            for i, name in enumerate(keys, 1):
                print(f"{i}. {name}({special[name]}")

            choice = input("Выберете номер папки").strip()

            if choice.isdigit() and 1 <= int(choice) <= len(keys):
                target = special[keys[int(choice) - 1]]
                if os.path.isdir(target):
                    current_path = target
                    print(f"Переход выполнен: {current_path}")
                else:
                    print("Папка не существует на диске.")
            else:
                print("Неверный выбор")

        case "2":
            analysis.show_windows_directory_stats(current_path)

        case "4":
            ok, types = analysis.analyze_windows_file_types(current_path)

            if ok and types:
                for ext, info in types.items():
                    print(f"{ext:<10} | {info['count']} шт. | {utils.format_size(info['total_size'])}")
            else:
                print("Файлы не найдены")

            attrs = analysis.get_windows_file_attributes_stats(current_path)
            print(f"Скрытых: {attrs['hidden']} | Системных: {attrs['system']} | Только чтениe: {attrs['readonly']}")

        case "3":
            while search.search_menu_handler(current_path):
                pass

        case _:
            print("Неизвестная команда. Выберите пункт от 1 до 6 (или 0 для выхода).")

    return current_path

def main() -> NoReturn:
    if not check_windows_environment():
        sys.exit(1)

    display_windows_banner()

    current_path = os.getcwd()

    while True:
        try:
            display_main_menu(current_path)
            command = input("Введите команду 0-6:").strip()

            if command == "0":
                print("Завершение работы программы. А жаль(")
                sys.exit(0)

            current_path = run_windows_command(command, current_path)

        except KeyboardInterrupt:
            print("Программа прервана пользователем. Капец(")
            sys.exit(0)
        except PermissionError:
            print("Ошибка доступа")
        except Exception as e:
            print(f"Произошла ошибка: {e}")

if __name__ == "__main__":
    main()
