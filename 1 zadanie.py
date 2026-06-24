import os
import sqlite3
import hashlib
from collections import defaultdict

DB_NAME = 'index.db'

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    # путь сделал primary key, чтобы дубли в бд не лезли
    c.execute('''CREATE TABLE IF NOT EXISTS files 
                 (path TEXT PRIMARY KEY, size INTEGER, mtime REAL, hash TEXT)''')
    conn.commit()
    return conn

def get_hash(filepath):
    h = hashlib.md5()
    try:
        with open(filepath, 'rb') as f:
            while chunk := f.read(8192):
                h.update(chunk)
        return h.hexdigest()
    except Exception as e:
        # если нет прав или файл занят, просто пропускаем
        return None

def scan_folder(folder, conn):
    print(f"\nНачинаю сканирование {folder}...")
    c = conn.cursor()
    count = 0

    for root, dirs, files in os.walk(folder):
        for file in files:
            path = os.path.join(root, file)
            try:
                stat = os.stat(path)
                size = stat.st_size
                mtime = stat.st_mtime

                c.execute("SELECT mtime, hash FROM files WHERE path=?", (path,))
                row = c.fetchone()

                if row and row[0] == mtime:
                    continue

                hash_val = get_hash(path)
                if hash_val:
                    c.execute("INSERT OR REPLACE INTO files VALUES (?, ?, ?, ?)",
                              (path, size, mtime, hash_val))
                    count += 1
            except PermissionError:
                pass
            except Exception as e:
                print(f"Ошибка с файлом {path}: {e}")

    conn.commit()
    print(f"Готово! Добавлено/обновлено файлов: {count}")

def find_duplicates(conn):
    print("\nИщу дубликаты (это может занять время)...")
    c = conn.cursor()
    c.execute("SELECT hash, path FROM files WHERE hash IS NOT NULL ORDER BY hash")

    hash_map = defaultdict(list)
    for hash_val, path in c.fetchall():
        hash_map[hash_val].append(path)

    found = 0
    for hash_val, paths in hash_map.items():
        if len(paths) > 1:
            found += 1
            print(f"\n[Найдено {len(paths)} копий, хеш: {hash_val[:8]}...]")
            for p in paths:
                print(f"  - {p}")

    if found == 0:
        print("Дубликатов не найдено, чистота!")
    else:
        print(f"\nИтого групп дубликатов: {found}")

def check_backup(source, backup, conn):
    print(f"\nСравниваю оригинал ({source}) и бэкап ({backup})...")
    missing = []

    for root, dirs, files in os.walk(source):
        for file in files:
            src_path = os.path.join(root, file)
            # чтобы пути совпадали относительно корня
            rel_path = os.path.relpath(src_path, source)
            bak_path = os.path.join(backup, rel_path)

            if not os.path.exists(bak_path):
                missing.append(f"НЕТ В БЭКАПЕ: {rel_path}")
                continue

            if os.path.getsize(src_path) != os.path.getsize(bak_path):
                missing.append(f"РАЗМЕР ОТЛИЧАЕТСЯ: {rel_path}")

    if not missing:
        print("Бэкап идеальный, всё на месте!")
    else:
        print(f"Найдено проблем: {len(missing)}")
        for m in missing[:15]:
            print(f"  - {m}")
        if len(missing) > 15:
            print(f"  ... и еще {len(missing) - 15} файлов.")

def main():
    conn = init_db()

    while True:
        print("1. Сканировать папку (обновить индекс)")
        print("2. Найти дубликаты")
        print("3. Проверить резервную копию")
        print("4. Выход")

        choice = input("\nВыбери пункт (1-4): ").strip()

        if choice == '1':
            path = input("Введи путь к папке: ").strip()
            if os.path.exists(path) and os.path.isdir(path):
                scan_folder(path, conn)
            else:
                print("Папка не найдена, проверь путь!")

        elif choice == '2':
            find_duplicates(conn)

        elif choice == '3':
            src = input("Путь к оригиналу: ").strip()
            bak = input("Путь к БЭКАПУ: ").strip()
            if os.path.isdir(src) and os.path.isdir(bak):
                check_backup(src, bak, conn)
            else:
                print("Какая-то из папок не существует.")

        elif choice == '4':
            print("Пока!")
            conn.close()
            break
        else:
            print("Я не понимаю такую команду, пиши цифру.")

if __name__ == "__main__":
    main()