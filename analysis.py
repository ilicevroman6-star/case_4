import os
import hashlib
from typing import Dict, Any, List, Tuple, Optional, Set
from collections import defaultdict
from datetime import datetime

import utils
import navigation

# Вспомогательные функции.

def _get_all_files(
        path: str,
        visited: Optional[Set[str]] = None,
        max_depth: int = 64,
        depth: int = 0,
) -> Tuple[List[Tuple[str, Dict[str, Any]]], List[Tuple[str, str]]]:
    """
    Recursively walks through a directory to collect all files.
    :param path: The absolute path to the starting directory.
    :param visited: A set of already visited paths to prevent infinite loops
                    (due to symlinks or junction points).
    :param max_depth: The maximum recursion depth allowed.
    :param depth: The current recursion depth (used internally).
    :return: A tuple containing two lists:
            1. A flat list of tuples (file_path, file_info_dict).
            2. A list of tuples (path, error_message) for inaccessible path.
    """

    files: List[Tuple[str, Dict[str, Any]]] = []
    errors: List[Tuple[str, str]] = []

    if visited is None:
        visited = set()

    try:
        norm = os.path.normcase(os.path.abspath(path))
    except OSError:
        errors.append((path, "Не удалось нормализовать путь"))

    if norm in visited:
        return files, errors
    visited.add(norm)

    if depth > max_depth:
        errors.append((path, f"Превышена максимальная глубина ({max_depth})"))
        return files, errors

    if not os.path.isdir(path):
        errors.append((path, "Не является каталогом"))
        return files, errors

    ok, items = navigation.list_directory(path)
    if not ok:
        errors.append((path, "Не удалось прочитать каталог"))
        return files, errors

    for item in items:
        name = item.get("name", "")
        if not name:
            continue
        full = os.path.join(path, name)
        itype = item.get("type", "file")

        if itype == "folder":
            sub_files, sub_errors = _get_all_files(full, visited, max_depth, depth + 1)
            files.extend(sub_files)
            errors.extend(sub_errors)
        else:
            files.append((full, item))

    return files, errors


def _is_system_file(full_path: str) -> bool:
    """
    Checks if a file has the Windows FILE_ATTRIBUTE_SYSTEM (0x4) attribute.

    :param full_path: The absolute path to the file to check.
    :return: True if the file has the system attribute, False otherwise
             (or if the OS is not Windows).
    """
    try:
        attrs = os.stat(full_path).st_file_attributes  # Windows-only
        return bool(attrs & 0x4)
    except (AttributeError, OSError):
        return False


def _is_readonly(full_path: str) -> bool:
    """
Checks if a file is write-protected (read-only).

    :param full_path: The absolute path to the file to check.
    :return: True if the file is read-only (cannot be written to), False otherwise.
    """
    try:
        return not os.access(full_path, os.W_OK)
    except OSError:
        return False

# Публичные функции.

def count_files(path: str) -> Tuple[bool, int]:
    """
    Recursively counts the total number of files in a Windows directory.

    :param path: The absolute path to the directory to analyze.
    :return: A tuple of (success_status, file_count).
             Returns (True, N) if successful, or (False, 0) if the directory does not exist.
    """
    if not os.path.isdir(path):
        return False, 0

    files, _errors = _get_all_files(path)
    return True, len(files)


def count_bytes(path: str) -> Tuple[bool, int]:
    """
    Recursively counts the total number of bytes in a Windows directory.
    :param path: The absolute path to the directory to analyze.
    :return: A tuple of (success_status, total_bytes).
             Returns (True, N) if successful, or (False, 0) if the directory does not exist.
    """
    if not os.path.isdir(path):
        return False, 0

    files, _errors = _get_all_files(path)
    total = 0
    for _full, info in files:
        size = info.get("size")
        if isinstance(size, int) and size > 0:
            total += size
    return True, total


def analyze_windows_file_types(path: str) -> Tuple[bool, Dict[str, Dict[str, Any]]]:
    """
Analyzes file types by extension and calculates the count and total size for each.

    :param path: The absolute path to the directory to analyze.
    :return: A tuple of (success_status, stats_dict).
             Returns (True, dict) if successful, or (False, {}) if the directory does not exist.
             The dict format is: {".ext": {"count": int, "total_size": int}, ...}.
    """
    if not os.path.isdir(path):
        return False, {}

    files, _errors = _get_all_files(path)
    stats = {}

    for full, info in files:
        ext = os.path.splitext(full)[1].lower()
        if ext == "":
            ext = "<no_ext>"
        if ext not in stats:
            stats[ext] = {'count': 0, 'total_size': 0}

        stats[ext]["count"] += 1
        size = info.get("size")
        if isinstance(size, int) and size > 0:
            stats[ext]["total_size"] += size

    return True, stats


def get_windows_file_attributes_stats(path: str) -> Dict[str, int]:
    """
    Recursively counts Windows file attributes: hidden, system, and read-only.

    :param path: The absolute path to the directory to analyze.
    :return: A dictionary with counts for each attribute:
             {"hidden": int, "system": int, "readonly": int}.
             Returns zeros if the directory does not exist.
    """
    stats = {"hidden": 0, "system": 0, "readonly": 0}

    if not os.path.isdir(path):
        return stats

    files, _errors = _get_all_files(path)
    for full, info in files:
        # hidden: сначала берём из list_directory, если нет — через utils
        if info.get("hidden") or utils.is_hidden_windows_file(full):
            stats["hidden"] += 1
        if _is_system_file(full):
            stats["system"] += 1
        if _is_readonly(full):
            stats["readonly"] += 1

    return stats


def show_windows_directory_stats(path: str) -> bool:
    """
    Prints a comprehensive summary report of a Windows directory.

    :param path: The absolute path to the directory to analyze and display.
    :return: True if the report was successfully generated, False if the directory
             does not exist or cannot be accessed.
    """
    print(f"\n=== Статистика: {path} ===\n")

    if not os.path.isdir(path):
        print("[!] Каталог не существует или недоступен.")
        return False

    ok_files, total_files = count_files(path)
    if not ok_files:
        print("[!] Не удалось прочитать каталог.")
        return False


    ok_bytes, total_bytes = count_bytes(path)

    dirs_count = 0
    ok_dir, items = navigation.list_directory(path)
    if ok_dir:
        for i in items:
            if i.get("type") == "folder":
                dirs_count += 1

    print(f"Файлов:        {total_files}")
    print(f"Подкаталогов:  {dirs_count} (верхний уровень)")
    print(f"Общий размер:  {utils.format_size(total_bytes) if ok_bytes else 'н/д'}")

    ok_types, types = analyze_windows_file_types(path)
    if ok_types and types:
        print("\n--- Топ расширений по размеру ---")

        items_list = list(types.items())

        for i in range(len(items_list)):
            for j in range(0, len(items_list) - i - 1):
                size1 = items_list[j][1]["total_size"]
                size2 = items_list[j + 1][1]["total_size"]
                if size1 < size2:
                    items_list[j], items_list[j + 1] = items_list[j + 1], items_list[j]

        top = items_list[:10]

        for ext, s in top:
            formatted_size = utils.format_size(s['total_size'])
            print(f"  {ext:<10} {s['count']:>6} шт.  {formatted_size:>10}")

    attrs = get_windows_file_attributes_stats(path)
    print("\n--- Атрибуты ---")
    print(f"  Скрытых:       {attrs['hidden']}")
    print(f"  Системных:     {attrs['system']}")
    print(f"  Только чтения: {attrs['readonly']}")

    files, errors = _get_all_files(path)

    valid_files = []
    for f, i in files:
        size = i.get("size")
        if isinstance(size, int) and size > 0:
            valid_files.append((f, i))

    for i in range(len(valid_files)):
        for j in range(0, len(valid_files) - i - 1):
            size1 = valid_files[j][1]["size"]
            size2 = valid_files[j + 1][1]["size"]
            if size1 < size2:
                valid_files[j], valid_files[j + 1] = valid_files[j + 1], valid_files[j]

    big = valid_files[:10]
    if big:
        print("\n--- Крупнейшие файлы ---")
        for full, info in big:
            print(f"  {utils.format_size(info['size']):>10}  {full}")

    if errors:
        print(f"\n[!] Пропущено из-за ошибок доступа: {len(errors)}")

    return True


def find_duplicate_files_recursive(
        path: str,
        checksum_func = None,
        visited = None,
) -> Dict[str, List[str]]:
    """
    Recursively finds duplicate files by content using hash sums.
    :param path: The absolute path to the starting directory to analyze.
    :param checksum_func: Optional custom function for hashing (SHA-256 by default).
    :param visited: A set of already visited paths to prevent infinite loops.
    :return: A dictionary mapping file hashes to lists of duplicate file paths.
    """

    if visited is None:
        visited = set()

    duplicates: Dict[str, List[str]] = defaultdict(list)


    def default_checksum(filepath):
        hasher = hashlib.md5()
        try:
            with open(filepath, "rb") as f:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    hasher.update(chunk)
            return hasher.hexdigest()
        except OSError:
            return ""

    if checksum_func is None:
        checksum_func = default_checksum

    files, _errors = _get_all_files(path)

    for full, info in files:
        norm_path = os.path.normcase(full)

        if norm_path in visited:
            continue
        visited.add(norm_path)

        file_hash = checksum_func(full)

        if file_hash == "":
            continue

        duplicates[file_hash].append(full)

    result = {}
    for h, paths in duplicates.items():
        if len(paths) > 1:
            result[h] = paths

    return result


def analyze_file_dependencies_recursive(
        root_path: str,
        target_extensions: list = None,
        dependency_tree: dict = None
) -> dict:
    """
    Recursively analyzes dependencies between files (e.g., -> .cpp).
    Searches for "#include" directives inside the file content.
    :param root_path: the absolute path to the starting directory.
    :param target_extensions: a list of file extensions to analyze.
                            Defaults to ['.cpp', '.h', '.hpp']. if None
    :param dependency_tree:A dictionary to accumulate dependency graph during recursion.
    :return: a dictionary representing the dependency graph, where keys are file paths
    and values are lists of included file names.
    """
    if dependency_tree is None:
        dependency_tree = {}

    if target_extensions is None:
        target_extensions = ['.cpp', '.h', '.c', '.hpp']

    files, _errors = _get_all_files(root_path)

    for full_path, info in files:
        ext = os.path.splitext(full_path)[1].lower()
        if ext not in target_extensions:
            continue

        if full_path not in dependency_tree:
            dependency_tree[full_path] = []

        try:
            with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    # Ищем строки, где есть #include
                    if '#include' in line:
                        start = line.find('"')
                        end = line.find('"', start + 1)

                        if start != -1 and end != -1:
                            included_file = line[start + 1:end]
                            dependency_tree[full_path].append(included_file)
        except OSError:
            continue

    return dependency_tree


from datetime import datetime


def predict_storage_growth_recursive(
        path: str,
        days_back: int = 30,
        growth_data: dict = None
) -> dict:
    """
    Recursively analyzes and predict data growth based on file modification dates.
    :param path: The absolute path to the starting directory.
    :param days_back: Number of days back to predict growth for.
    :param growth_data: A dictionary to accumulate growth graph during recursion.
    :return: a dictionary mapping directory path to their estimated growth rate in MB per day.
    """
    if growth_data is None:
        growth_data = {}

    files, _errors = _get_all_files(path)
    if not files:
        growth_data[path] = 0.0
        return growth_data

    daily_sizes = {}
    for full_path, info in files:
        date_str = info.get("modified")  # формат 'YYYY-MM-DD'
        size = info.get("size")

        if date_str and isinstance(size, int) and size > 0:
            if date_str not in daily_sizes:
                daily_sizes[date_str] = []
            daily_sizes[date_str].append(size)

    if not daily_sizes:
        growth_data[path] = 0.0
        return growth_data

    points = []
    for date_str, sizes in daily_sizes.items():
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            day_number = dt.toordinal()
            total_mb = sum(sizes) / (1024 * 1024)
            points.append((day_number, total_mb))
        except ValueError:
            continue

    if len(points) < 2:
        growth_data[path] = 0.0
        return growth_data

    n = len(points)
    sum_x = sum(p[0] for p in points)
    sum_y = sum(p[1] for p in points)
    sum_xy = sum(p[0] * p[1] for p in points)
    sum_x2 = sum(p[0] * p[0] for p in points)

    numerator = n * sum_xy - sum_x * sum_y
    denominator = n * sum_x2 - sum_x * sum_x

    if denominator == 0:
        growth_data[path] = 0.0
    else:
        slope = numerator / denominator
        growth_data[path] = round(slope, 4)

    return growth_data
