import math
import os
import re
import hashlib
import stat
import subprocess
import sys
from typing import List, Dict, Any, Tuple
import utils
import navigation
import analysis

def find_files_windows(
    pattern: str,
    path: str,
    case_sensitive: bool = False
) -> List[str]:
    """
    Recursively searches for files matching a Windows wildcard pattern.

    :param pattern: The filename pattern to match (supports '*' and '?'
                    wildcards).
    :param path: The absolute path to the starting Windows directory.
    :param case_sensitive: Whether the search is case-sensitive.
                           Defaults to False.
    :return: A list of full file paths matching the specified pattern.
    """
    success_count, total_files = analysis.count_files(path)
    if not success_count or total_files == 0:
        return []

    escaped_pattern = re.escape(pattern)
    regex_pattern = escaped_pattern.replace(r"\*", ".*").replace(r"\?", ".")

    if not case_sensitive:
        regex_pattern = regex_pattern.lower()

    processed = [0]

    def search_recursive(current_path: str) -> List[str]:
        """Recursively collect file paths matching the regex pattern."""
        found = []
        success, items = navigation.list_directory(current_path)
        if not success:
            return found

        for item in items:
            full_path = os.path.join(current_path, item['name'])

            if item['type'] == 'folder':
                found.extend(search_recursive(full_path))
            else:
                processed[0] += 1

                percent = int((processed[0] / total_files) * 100)
                filled = int(20 * processed[0] // total_files)
                bar = "█" * filled + "-" * (20 - filled)
                print(
                    f"\rПрогресс: [{bar}] {percent}% "
                    f"({processed[0]}/{total_files})",
                    end=""
                )

                file_name = (
                    item['name'] if case_sensitive else item['name'].lower()
                )
                if re.fullmatch(regex_pattern, file_name):
                    found.append(full_path)

        return found

    return search_recursive(path)

def find_by_windows_extension(
    extensions: List[str],
    path: str
) -> List[str]:
    """
    Recursively searches for files matching a list of Windows extensions.

    :param extensions: A list of file extensions to search for
                       (e.g., ['.exe', 'msi', '.dll']).
    :param path: The absolute path to the starting Windows directory.
    :return: A list of full file paths matching the specified extensions.
    """
    if not extensions:
        return []

    success, stats = analysis.analyze_windows_file_types(path)
    if not success or not stats:
        return []

    valid_extensions = set()
    for ext in extensions:
        clean_ext = ext.lower()
        if not clean_ext.startswith("."):
            clean_ext = "." + clean_ext

        if clean_ext in stats and stats[clean_ext]["count"] > 0:
            valid_extensions.add(clean_ext)

    if not valid_extensions:
        return []

    def search_recursive(current_path: str) -> List[str]:
        """Recursively collect file paths with matching extensions."""
        found = []
        dir_success, items = navigation.list_directory(current_path)
        if not dir_success:
            return found

        for item in items:
            full_path = os.path.join(current_path, item["name"])

            if item["type"] == "folder":
                found.extend(search_recursive(full_path))
            else:
                file_ext = os.path.splitext(item["name"])[1].lower()
                if file_ext in valid_extensions:
                    found.append(full_path)

        return found

    return search_recursive(path)

def find_large_files_windows(
    min_size_mb: float,
    path: str
) -> List[Dict[str, Any]]:
    """
    Recursively searches for files exceeding a minimum size in megabytes.

    :param min_size_mb: The minimum file size threshold in megabytes.
    :param path: The absolute path to the starting Windows directory.
    :return: A list of dictionaries containing file details:
             [{'path': str, 'size_mb': float, 'type': str}, ...].
    """
    min_bytes = min_size_mb * 1024 * 1024
    success, total_bytes = analysis.count_bytes(path)
    if not success or total_bytes < min_bytes:
        return []

    def search_recursive(current_path: str) -> List[Dict[str, Any]]:
        """Recursively collect metadata for files meeting the size limit."""
        found = []
        dir_success, items = navigation.list_directory(current_path)
        if not dir_success:
            return found

        for item in items:
            full_path = os.path.join(current_path, item["name"])

            if item["type"] == "folder":
                found.extend(search_recursive(full_path))
            else:
                size_bytes = item.get("size", 0)
                if size_bytes >= min_bytes:
                    size_mb = round(size_bytes / (1024 * 1024), 2)
                    file_ext = (
                            os.path.splitext(item["name"])[1].lower()
                            or "<no_ext>"
                    )
                    found.append({
                        "path": full_path,
                        "size_mb": size_mb,
                        "type": file_ext
                    })

        return found

    return search_recursive(path)

def find_windows_system_files(path: str) -> List[str]:
    """
    Recursively searches for Windows system files (.exe, .dll, .sys).

    Checks system directories (such as Windows, System32, SysWOW64) within
    the given path while excluding standard user special folders.

    :param path: The absolute path to the directory to scan.
    :return: A list of full paths to detected Windows system files.
    """
    if not os.path.isdir(path):
        return []

    system_extensions = {".exe", ".dll", ".sys"}
    system_dir_names = {"windows", "system32", "syswow64", "drivers"}

    special_folders = navigation.get_windows_special_folders()
    user_dirs = {
        os.path.normcase(os.path.abspath(folder))
        for folder in special_folders.values()
    }

    normalized_root = os.path.normcase(os.path.abspath(path))
    if normalized_root in user_dirs:
        return []

    def is_system_location(dir_path: str) -> bool:
        """Check if a directory path belongs to a Windows system folder."""
        parts = os.path.normcase(os.path.abspath(dir_path)).split(os.sep)
        return any(part in system_dir_names for part in parts)

    def search_recursive(current_path: str) -> List[str]:
        """Recursively collect Windows system files from system folders."""
        found = []
        norm_current = os.path.normcase(os.path.abspath(current_path))
        if norm_current in user_dirs:
            return found

        success, items = navigation.list_directory(current_path)
        if not success:
            return found

        in_system_dir = is_system_location(current_path)

        for item in items:
            full_path = os.path.join(current_path, item["name"])

            if item["type"] == "folder":
                found.extend(search_recursive(full_path))
            elif in_system_dir:
                file_ext = os.path.splitext(item["name"])[1].lower()
                if file_ext in system_extensions:
                    found.append(full_path)

        return found

    return search_recursive(path)

def search_menu_handler(current_path: str) -> bool:
    """
    Interactive search menu handler for Windows directories.

    :param current_path: The directory path where the search is performed.
    :return: True if the user wants to continue searching, False to exit.
    """
    print(f"\n=== Меню поиска (Текущая папка: {current_path}) ===")

    ok_files, total_files = analysis.count_files(current_path)
    ok_bytes, total_bytes = analysis.count_bytes(current_path)
    if ok_files and ok_bytes:
        total_mb = round(total_bytes / (1024 * 1024), 2)
        print(f"Всего в каталоге: {total_files} файлов ({total_mb} МБ)")

    print("1. Поиск по шаблону (*, ?)")
    print("2. Поиск по расширениям (.exe, .txt и др.)")
    print("3. Поиск крупных файлов (по размеру в МБ)")
    print("4. Поиск системных файлов Windows")
    print("0. Вернуться в главное меню")

    choice = input("Выберите пункт меню: ").strip()

    match choice:
        case "1":
            pattern = input("Введите шаблон (например, *.txt): ").strip()
            case_input = input("Учитывать регистр? (y/n): ").strip().lower()
            results = find_files_windows(
                pattern, current_path, case_input == "y"
            )
            format_windows_search_results(results, "pattern")

        case "2":
            raw_exts = input(
                "Введите расширения через запятую (например, .exe, .dll): "
            ).strip()
            extensions = [
                ext.strip() for ext in raw_exts.split(",") if ext.strip()
            ]
            results = find_by_windows_extension(extensions, current_path)
            format_windows_search_results(results, "extension")

        case "3":
            try:
                min_mb = float(
                    input("Введите минимальный размер в МБ: ").strip()
                )
            except ValueError:
                print("Ошибка: нужно ввести число.")
                return True

            results = find_large_files_windows(min_mb, current_path)
            format_windows_search_results(results, "large")

        case "4":
            results = find_windows_system_files(current_path)
            format_windows_search_results(results, "system")

        case "0":
            return False

        case _:
            print("Неверный выбор. Пожалуйста, введите число от 0 до 4.")

    again = input("\nПродолжить поиск? (y/n): ").strip().lower()
    return again == "y"

def format_windows_search_results(
    results: List[Any],
    search_type: str
) -> None:
    """
    Format and print Windows search results based on the search type.

    :param results: A list of file paths (str) or file info dictionaries
                    (for 'large' search type).
    :param search_type: The type of search performed ('pattern', 'extension',
                        'large', or 'system').
    """
    titles = {
        "pattern": "Результаты поиска по шаблону",
        "extension": "Результаты поиска по расширениям",
        "large": "Найденные крупные файлы",
        "system": "Найденные системные файлы Windows"
    }
    header = titles.get(search_type, "Результаты поиска")

    print(f"\n{'=' * 50}")
    print(f"{header} (Всего: {len(results)})")
    print(f"{'=' * 50}")

    if not results:
        print("Файлы не найдены.")
        return

    root_paths: List[str] = []

    for index, item in enumerate(results, start=1):
        if search_type == "large" and isinstance(item, dict):
            path = item["path"]
            size_bytes = int(item["size_mb"] * 1024 * 1024)
            formatted_size = utils.format_size(size_bytes)
            file_type = item.get("type", "")
            print(f"{index}. {path}")
            print(f"   Размер: {formatted_size} | Тип: {file_type}")
            root_paths.append(path)
        else:
            path = str(item)
            try:
                size_bytes = os.path.getsize(path)
                formatted_size = utils.format_size(size_bytes)
            except OSError:
                formatted_size = "Неизвестно"

            print(f"{index}. {path} ({formatted_size})")
            root_paths.append(path)

    common_dir = (
        os.path.dirname(root_paths)
        if len(root_paths) == 1
        else os.path.commonpath(root_paths)
    )
    if os.path.isfile(common_dir):
        common_dir = os.path.dirname(common_dir)

    attr_stats = analysis.get_windows_file_attributes_stats(common_dir)
    print(f"{'-' * 50}")
    print(
        f"Атрибуты файлов в каталоге ({common_dir}): "
        f"Скрытые: {attr_stats['hidden']} | "
        f"Системные: {attr_stats['system']} | "
        f"Только чтение: {attr_stats['readonly']}"
    )
    print(f"{'=' * 50}")

def recursive_content_search(
    root_path: str,
    search_pattern: str,
    file_extensions: List[str] = None,
    content_cache: Dict[str, str] = None
) -> List[Tuple[str, List[int]]]:
    """
    Recursively search for text in file contents, with caching.

    Args:
        root_path: Directory to walk.
        search_pattern: Regex or plain text; an invalid regex is treated
            as a literal string.
        file_extensions: Extensions to include, e.g. ['.txt', 'py'];
            None means all files.
        content_cache: Dict {path: file_text}. Filled during the search
            and reused on later calls so files are not re-read from disk.

    Returns:
        List of (path, [line_numbers]) for files with matches;
        line numbers start at 1.
    """
    try:
        regex = re.compile(search_pattern)
    except re.error:
        regex = re.compile(re.escape(search_pattern))

    extensions = None
    if file_extensions:
        extensions = tuple(
            (e if e.startswith(".") else "." + e).lower()
            for e in file_extensions
        )

    results: List[Tuple[str, List[int]]] = []

    for dirpath, dirnames, filenames in os.walk(root_path):
        for name in filenames:
            if extensions and not name.lower().endswith(extensions):
                continue

            path = os.path.join(dirpath, name)
            found: List[int] = []

            try:
                if content_cache is not None and path in content_cache:
                    lines = content_cache[path].splitlines()
                    found = [i for i, line in enumerate(lines, 1)
                             if regex.search(line)]
                else:
                    with open(path, "rb") as f:
                        if b"\x00" in f.read(4096):
                            continue

                    can_cache = content_cache is not None

                    for encoding in ("utf-8-sig", "cp1251"):
                        found, collected = [], []
                        try:
                            with open(path, "r", encoding=encoding) as f:
                                for line_no, line in enumerate(f, 1):
                                    if regex.search(line):
                                        found.append(line_no)
                                    if can_cache:
                                        collected.append(line)
                        except UnicodeDecodeError:
                            found = []
                            continue
                        if can_cache:
                            content_cache[path] = "".join(collected)
                        break
            except OSError:
                continue

            if found:
                results.append((path, found))

    return results

def smart_recursive_search(
        root_path: str,
        query: str,
        search_context: Dict[str, Any] = None,
        relevance_threshold: float = 0.5
) -> List[Tuple[str, float]]:
    """
    Recursive search with semantic relevance and context.

    Files are ranked with TF-IDF. Words are reduced to stems, so Russian
    and English word forms match each other (file / files, файл / файлов),
    and the query is expanded with synonyms passed in the context.

    Args:
        root_path: Directory to walk.
        query: Search query.
        search_context: Dict that is read and updated between calls:
            "history" - previous queries (their words only boost files
                that already match the current query);
            "extensions" - file types to search, e.g. ['.txt', 'md'];
            "synonyms" - synonym groups, one string of words per group,
                e.g. ['car auto машина']; there are no built-in groups;
            "index" - cache of file words filled by the function:
                {path: (mtime, {word: count})}; a file is read again
                only if its mtime has changed;
            "results" - cache of finished searches, valid while the
                query, threshold and files stay the same.
            Pass the same dict to every call to reuse the caches.
        relevance_threshold: Minimum relevance from 0 to 1. Scores are
            divided by the best score, so the best file always has 1.0.

    Returns:
        List of (path, relevance) sorted from most to least relevant.
    """
    ctx = {} if search_context is None else search_context
    history = ctx.setdefault("history", [])
    index = ctx.setdefault("index", {})
    results_cache = ctx.setdefault("results", {})
    extensions = tuple(
        (e if e.startswith(".") else "." + e).lower()
        for e in ctx.get("extensions", [])
    )

    stem = re.compile(
        r"(\w{3,}?)"
        r"(?:ами|ов|ам|ах|ом|[ыио]й|ая|[аяоеиыуюьй]|ing|ed|es|s|e)?\b"
    )

    query_terms = stem.findall(query.lower())
    weights = {}
    for group in ctx.get("synonyms", []):
        terms = stem.findall(group.lower())
        if set(terms) & set(query_terms):
            weights.update({term: 0.5 for term in terms})
    weights.update({term: 1.0 for term in query_terms})
    if not weights:
        return []

    boosts = {}
    for old in history[-5:]:
        if old != query:
            for term in stem.findall(old.lower()):
                boosts[term] = 0.3
    if not history or history[-1] != query:
        history.append(query)

    files = []
    for dirpath, _, names in os.walk(root_path):
        for name in names:
            if extensions and not name.lower().endswith(extensions):
                continue
            path = os.path.join(dirpath, name)
            try:
                files.append((path, os.path.getmtime(path)))
            except OSError:
                pass

    cache_key = (
        tuple(sorted(weights.items())),
        tuple(sorted(boosts.items())),
        relevance_threshold,
        tuple(sorted(files)),
    )
    if cache_key in results_cache:
        return list(results_cache[cache_key])

    for path, mtime in files:
        if path in index and index[path][0] == mtime:
            continue
        text = ""
        try:
            with open(path, "rb") as f:
                data = f.read()
            if b"\x00" not in data[:4096]:
                try:
                    text = data.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = data.decode("cp1251", errors="ignore")
        except OSError:
            pass
        words = (os.path.basename(path) + " ") * 3 + text
        counts = {}
        for word in stem.findall(words.lower()):
            counts[word] = counts.get(word, 0) + 1
        index[path] = (mtime, counts)

    docs = {path: index[path][1] for path, _ in files}
    docs = {path: c for path, c in docs.items() if sum(c.values()) > 0}
    if not docs:
        return []

    idf = {
        term: math.log(
            (1 + len(docs)) / (1 + sum(term in c for c in docs.values()))
        ) + 1
        for term in {**boosts, **weights}
    }
    scores = {}
    for path, counts in docs.items():
        total = sum(counts.values())
        score = sum(w * counts.get(t, 0) / total * idf[t]
                    for t, w in weights.items())
        if score > 0:
            score += sum(w * counts.get(t, 0) / total * idf[t]
                         for t, w in boosts.items())
        scores[path] = score

    best = max(scores.values())
    if best == 0:
        return []

    ranked = [
        (path, round(score / best, 4))
        for path, score in scores.items()
        if score > 0 and score / best >= relevance_threshold
    ]
    ranked.sort(key=lambda item: (-item[1], item[0]))

    results_cache[cache_key] = list(ranked)
    return ranked

def recursive_security_scan(
        root_path: str,
        security_rules: Dict[str, Any],
        scan_context: Dict[str, Any] = None
) -> Dict[str, List[Dict]]:
    """
    Recursively scan a file system for Windows security threats.

    Checks performed for every file and directory under root_path:
        1. executable files in atypical locations (Temp, Downloads, ...)
           and executables disguised with a document extension;
        2. overly open access rights (writable by everyone);
        3. hidden files and directories;
        4. SHA-256 hashes of suspicious executables, compared with a list
           of known bad hashes;
        5. a trust map of directories (trusted / neutral / untrusted /
           suspicious), where a directory containing a dangerous finding
           makes all its parent directories suspicious;
        6. Windows Defender (MpCmdRun.exe) scan of suspicious files, used
           only on Windows when the utility is available.

    Args:
        root_path: Directory to walk.
        security_rules: Dict of optional settings:
            "executable_extensions" - extensions treated as executable;
            "atypical_dirs" - directory names where executables are
                unexpected, e.g. ['temp', 'downloads'];
            "trusted_dirs" - trusted path prefixes, e.g. ['c:/windows'];
            "bad_hashes" - known malicious SHA-256 hashes;
            "check_permissions" - check access rights (default True);
            "use_defender" - use Windows Defender if present (default
                True).
        scan_context: Dict that is read and updated between calls:
            "hashes" - cache {path: (mtime, sha256)}; a file is hashed
                again only if its mtime has changed.

    Returns:
        Dict with the lists "critical", "high", "medium" and "low", each
        holding findings {"path", "reason", optional "sha256"}, and the
        list "trust_map" of {"path", "trust"} items.
    """
    ctx = {} if scan_context is None else scan_context
    hash_cache = ctx.setdefault("hashes", {})

    exec_ext = tuple(
        (e if e.startswith(".") else "." + e).lower()
        for e in security_rules.get(
            "executable_extensions",
            [".exe", ".dll", ".bat", ".cmd", ".ps1", ".vbs", ".js",
             ".scr", ".com", ".msi", ".jar"]
        )
    )
    atypical = {
        d.lower() for d in security_rules.get(
            "atypical_dirs",
            ["temp", "tmp", "downloads", "appdata", "$recycle.bin",
             "public"]
        )
    }
    trusted = [
        t.lower().replace("\\", "/").rstrip("/")
        for t in security_rules.get(
            "trusted_dirs",
            ["c:/windows", "c:/program files", "c:/program files (x86)"]
        )
    ]
    bad_hashes = {h.lower() for h in security_rules.get("bad_hashes", [])}
    check_perms = security_rules.get("check_permissions", True)
    doc_ext = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".txt", ".jpg",
               ".png")

    defender = None
    if security_rules.get("use_defender", True) and sys.platform == "win32":
        candidate = os.path.join(
            os.environ.get("ProgramFiles", r"C:\Program Files"),
            "Windows Defender", "MpCmdRun.exe"
        )
        if os.path.isfile(candidate):
            defender = candidate

    root = os.path.normpath(root_path)
    found = []
    dir_levels = {}

    for dirpath, dirnames, filenames in os.walk(root):
        norm = dirpath.lower().replace("\\", "/").rstrip("/")
        if any(norm == t or norm.startswith(t + "/") for t in trusted):
            dir_levels[dirpath] = "trusted"
        elif set(norm.split("/")) & atypical:
            dir_levels[dirpath] = "untrusted"
        else:
            dir_levels[dirpath] = "neutral"

        entries = [(n, False) for n in filenames]
        entries += [(n, True) for n in dirnames]
        for name, is_dir in entries:
            path = os.path.join(dirpath, name)
            try:
                st = os.lstat(path)
            except OSError:
                continue
            if stat.S_ISLNK(st.st_mode):
                continue

            lower = name.lower()
            is_exec = not is_dir and lower.endswith(exec_ext)
            start = len(found)

            if is_exec and dir_levels[dirpath] == "untrusted":
                found.append({
                    "level": "high", "path": path,
                    "reason": "Executable file in an atypical location"
                })
            if is_exec:
                inner_ext = os.path.splitext(os.path.splitext(lower)[0])[1]
                if inner_ext in doc_ext:
                    found.append({
                        "level": "high", "path": path,
                        "reason": "Executable disguised as a document"
                    })

            attrs = getattr(st, "st_file_attributes", 0)
            if attrs & stat.FILE_ATTRIBUTE_HIDDEN or name.startswith("."):
                kind = "directory" if is_dir else "file"
                found.append({
                    "level": "high" if is_exec else "low", "path": path,
                    "reason": "Hidden " + ("executable " if is_exec else "")
                    + kind
                })

            if check_perms:
                too_open = False
                if sys.platform == "win32":
                    if is_dir or is_exec:
                        try:
                            acl = subprocess.run(
                                ["icacls", path], capture_output=True,
                                text=True, errors="ignore", timeout=10
                            ).stdout
                        except (OSError, subprocess.SubprocessError):
                            acl = ""
                        for line in acl.lower().splitlines():
                            who = ("everyone:", "users:")
                            if any(w in line for w in who) and re.search(
                                    r"\((?:f|m|w|wd|ad)\)", line):
                                too_open = True
                else:
                    sticky = is_dir and st.st_mode & stat.S_ISVTX
                    too_open = bool(st.st_mode & stat.S_IWOTH) and not sticky
                if too_open:
                    found.append({
                        "level": "high" if is_exec else "medium",
                        "path": path,
                        "reason": "Writable by everyone"
                    })

            if is_exec and len(found) > start:
                cached = hash_cache.get(path)
                if cached and cached[0] == st.st_mtime:
                    digest = cached[1]
                else:
                    sha = hashlib.sha256()
                    try:
                        with open(path, "rb") as f:
                            for chunk in iter(lambda: f.read(1 << 20), b""):
                                sha.update(chunk)
                        digest = sha.hexdigest()
                    except OSError:
                        digest = None
                    hash_cache[path] = (st.st_mtime, digest)

                if digest in bad_hashes:
                    found.append({
                        "level": "critical", "path": path,
                        "reason": "Hash matches a known malicious file"
                    })
                if defender:
                    try:
                        scan = subprocess.run(
                            [defender, "-Scan", "-ScanType", "3", "-File",
                             path, "-DisableRemediation"],
                            capture_output=True, timeout=120
                        )
                        if scan.returncode == 2:
                            found.append({
                                "level": "critical", "path": path,
                                "reason": "Windows Defender found a threat"
                            })
                    except (OSError, subprocess.SubprocessError):
                        pass
                for item in found[start:]:
                    item["sha256"] = digest

    flagged = set()
    for item in found:
        if item["level"] in ("critical", "high"):
            flagged.add(os.path.dirname(item["path"]))
    for folder in flagged:
        dir_levels[folder] = "untrusted"
        parent = os.path.dirname(folder)
        while parent in dir_levels and parent != folder:
            if dir_levels[parent] == "neutral":
                dir_levels[parent] = "suspicious"
            folder, parent = parent, os.path.dirname(parent)

    report = {"critical": [], "high": [], "medium": [], "low": []}
    for item in found:
        report[item.pop("level")].append(item)
    report["trust_map"] = [
        {"path": path, "trust": trust}
        for path, trust in sorted(dir_levels.items())
    ]
    return report
