from abc import ABC, abstractmethod
from pathlib import Path
import sqlite3

from model import (
    Guide,
    Marker,
    Moderator,
    Panorama,
    Review,
    Tour,
    Traveler,
    User,
)


class UserRepositoryInterface(ABC):

  @abstractmethod
  def get_by_id(self, user_id: str) -> User | None:
    pass

  @abstractmethod
  def save(self, user: User) -> None:
    pass


class TourRepositoryInterface(ABC):

  @abstractmethod
  def get_all(self) -> list[Tour]:
    pass

  @abstractmethod
  def save(self, tour: Tour) -> None:
    pass

  @abstractmethod
  def update(self, tour: Tour) -> None:
    pass

  @abstractmethod
  def add_review(self, tour_id: str, review: Review) -> None:
    pass

  @abstractmethod
  def delete(self, tour_id: str) -> None:
    pass


class DatabaseManager:
  """Управление подключением к SQLite и локальным объектным хранилищем S3/MinIO."""

  def __init__(
      self, db_path: str = "walk360.db", storage_dir: str = "storage/panoramas"
  ):
    self.db_path = db_path
    db_dir = Path(db_path).parent
    if str(db_dir) not in ("", "."):
      db_dir.mkdir(parents=True, exist_ok=True)
    self.storage_path = Path(storage_dir)
    self.storage_path.mkdir(parents=True, exist_ok=True)
    self._init_schema()

  def get_connection(self) -> sqlite3.Connection:
    conn = sqlite3.connect(self.db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

  def _init_schema(self) -> None:
    with self.get_connection() as conn:
      markers_existed = (
          conn.execute(
              "SELECT 1 FROM sqlite_master WHERE type='table' AND name='markers'"
          ).fetchone()
          is not None
      )
      conn.executescript("""
          CREATE TABLE IF NOT EXISTS users (
              id TEXT PRIMARY KEY,
              role TEXT NOT NULL,
              password TEXT NOT NULL
          );

          CREATE TABLE IF NOT EXISTS tours (
              id TEXT PRIMARY KEY,
              title TEXT NOT NULL,
              description TEXT NOT NULL,
              status TEXT NOT NULL,
              category TEXT NOT NULL,
              country TEXT NOT NULL,
              city TEXT NOT NULL,
              price TEXT NOT NULL,
              submitted_date TEXT NOT NULL,
              moderation_comment TEXT DEFAULT '',
              author_id TEXT NOT NULL,
              FOREIGN KEY (author_id) REFERENCES users(id) ON DELETE SET NULL
          );

          CREATE TABLE IF NOT EXISTS panoramas (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              tour_id TEXT NOT NULL,
              title TEXT NOT NULL,
              marker_text TEXT NOT NULL,
              has_audio INTEGER NOT NULL,
              file_url TEXT NOT NULL,
              marker_yaw REAL DEFAULT 45.0,
              marker_pitch REAL DEFAULT 0.15,
              FOREIGN KEY (tour_id) REFERENCES tours(id) ON DELETE CASCADE
          );

          CREATE TABLE IF NOT EXISTS markers (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              panorama_id INTEGER NOT NULL,
              marker_text TEXT NOT NULL,
              marker_yaw REAL DEFAULT 45.0,
              marker_pitch REAL DEFAULT 0.15,
              FOREIGN KEY (panorama_id) REFERENCES panoramas(id)
                  ON DELETE CASCADE
          );

          CREATE TABLE IF NOT EXISTS reviews (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              tour_id TEXT NOT NULL,
              author_id TEXT NOT NULL,
              rating INTEGER NOT NULL,
              text TEXT NOT NULL,
              FOREIGN KEY (tour_id) REFERENCES tours(id) ON DELETE CASCADE,
              FOREIGN KEY (author_id) REFERENCES users(id) ON DELETE CASCADE
          );
      """)
      # Миграция существующих баз: добавляем вертикальную координату метки.
      columns = {
          row["name"]
          for row in conn.execute("PRAGMA table_info(panoramas)").fetchall()
      }
      if "marker_pitch" not in columns:
        conn.execute(
            "ALTER TABLE panoramas ADD COLUMN marker_pitch REAL DEFAULT 0.15"
        )
      if not markers_existed:
        # Переносим одиночные метки старой схемы в отдельную таблицу.
        conn.execute(
            """
            INSERT INTO markers (
                panorama_id, marker_text, marker_yaw, marker_pitch
            )
            SELECT id, marker_text,
                   COALESCE(marker_yaw, 45.0),
                   COALESCE(marker_pitch, 0.15)
            FROM panoramas
            """
        )


class SQLiteUserRepository(UserRepositoryInterface):

  def __init__(self, db: DatabaseManager):
    self.db = db
    self._seed_initial_users()

  def _seed_initial_users(self) -> None:
    initial = [
        Guide("anna@walk360.by", "123456"),
        Guide("petr@walk360.by", "123456"),
        Guide("oleg@walk360.by", "123456"),
        Moderator("ivan@walk360.by", "123456"),
        Traveler("ilya@walk360.by", "123456"),
    ]
    for user in initial:
      if not self.get_by_id(user.id):
        self.save(user)

  def _map_row(self, row: sqlite3.Row) -> User:
    role = row["role"]
    uid = row["id"]
    pwd = row["password"]
    if role == "Гид":
      return Guide(uid, pwd)
    if role == "Модератор":
      return Moderator(uid, pwd)
    return Traveler(uid, pwd)

  def get_by_id(self, user_id: str) -> User | None:
    with self.db.get_connection() as conn:
      row = conn.execute(
          "SELECT id, role, password FROM users WHERE id = ?", (user_id,)
      ).fetchone()
      return self._map_row(row) if row else None

  def save(self, user: User) -> None:
    with self.db.get_connection() as conn:
      conn.execute(
          "INSERT OR REPLACE INTO users (id, role, password) VALUES (?, ?, ?)",
          (user.id, user.role, user.password),
      )


class SQLiteTourRepository(TourRepositoryInterface):

  def __init__(self, db: DatabaseManager):
    self.db = db
    self._seed_initial_tours()
  def _seed_initial_tours(self) -> None:
    if self.get_all():
      return
    seed_tours = [
        Tour(
            "t1",
            "Топ-5 замков Шотландии",
            "Этот замок был построен в XIII веке на вершине потухшего вулкана.",
            Guide("anna@walk360.by"),
            status="PUBLISHED",
            category="Замки",
            country="Великобритания",
            city="Эдинбург",
            price="Бесплатно",
            submitted_date="10.05.2024",
            panoramas=[
                Panorama(
                    "Внутренний двор замка",
                    "Этот замок был построен в XIII веке на вершине потухшего вулкана.",
                    True,
                    "storage/panoramas/scotland_yard.jpg",
                    45.0,
                ),
                Panorama(
                    "Главный рыцарский зал",
                    "Коллекция средневековых рыцарских доспехов и знамён.",
                    True,
                    "storage/panoramas/scotland_hall.jpg",
                    130.0,
                ),
            ],
        ),
        Tour(
            "t2",
            "Секретные дворики Петербурга",
            "Уникальные дворы-колодцы и парадные исторического центра.",
            Guide("petr@walk360.by"),
            status="ON_MODERATION",
            category="Памятники",
            country="Россия",
            city="Санкт-Петербург",
            price="15 BYN",
            submitted_date="12.05.2024",
            panoramas=[
                Panorama(
                    "Двор-колодец на Невском",
                    "Знаменитый восьмиугольный двор-колодец доходного дома XIX века.",
                    True,
                    "storage/panoramas/spb_yard.jpg",
                    60.0,
                ),
                Panorama(
                    "Парадная с витражами",
                    "Сохранившиеся дореволюционные витражи и кованые перила.",
                    True,
                    "storage/panoramas/spb_stairs.jpg",
                    150.0,
                ),
            ],
        ),
        Tour(
            "t3",
            "Мачу-Пикчу",
            "Прогулка по древнему городу инков высоко в Андах.",
            Guide("oleg@walk360.by"),
            status="ON_MODERATION",
            category="Парки",
            country="Перу",
            city="Куско",
            price="20 BYN",
            submitted_date="14.05.2024",
            panoramas=[
                Panorama(
                    "Храм Солнца (Интиуатана)",
                    "Священный ритуальный камень инков на вершине террасы.",
                    True,
                    "storage/panoramas/machu_temple.jpg",
                    80.0,
                ),
                Panorama(
                    "Земледельческие террасы",
                    "Ступенчатые террасы на высоте 2430 метров над уровнем моря.",
                    True,
                    "storage/panoramas/machu_terraces.jpg",
                    210.0,
                ),
            ],
        ),
    ]
    for tour in seed_tours:
      self.save(tour)
  def get_all(self) -> list[Tour]:
    tours: list[Tour] = []
    with self.db.get_connection() as conn:
      tour_rows = conn.execute("SELECT * FROM tours").fetchall()
      for row in tour_rows:
        pano_rows = conn.execute(
            "SELECT * FROM panoramas WHERE tour_id = ?", (row["id"],)
        ).fetchall()
        panoramas = []
        for p in pano_rows:
          marker_rows = conn.execute(
              "SELECT * FROM markers WHERE panorama_id = ? ORDER BY id",
              (p["id"],),
          ).fetchall()
          markers = [
              Marker(
                  text=m["marker_text"],
                  yaw=(
                      float(m["marker_yaw"])
                      if m["marker_yaw"] is not None
                      else 45.0
                  ),
                  pitch=(
                      float(m["marker_pitch"])
                      if m["marker_pitch"] is not None
                      else 0.15
                  ),
                  marker_id=m["id"],
              )
              for m in marker_rows
          ]
          panoramas.append(
              Panorama(
                  title=p["title"],
                  has_audio=bool(p["has_audio"]),
                  file_url=p["file_url"],
                  markers=markers,
                  pano_id=p["id"],
              )
          )

        rev_rows = conn.execute(
            "SELECT * FROM reviews WHERE tour_id = ?", (row["id"],)
        ).fetchall()
        reviews = [
            Review(Traveler(r["author_id"]), r["rating"], r["text"])
            for r in rev_rows
        ]

        tour = Tour(
            tour_id=row["id"],
            title=row["title"],
            description=row["description"],
            author=Guide(row["author_id"]),
            status=row["status"],
            category=row["category"],
            country=row["country"],
            city=row["city"],
            price=row["price"],
            submitted_date=row["submitted_date"],
            panoramas=panoramas,
            moderation_comment=row["moderation_comment"] or "",
        )
        tour.reviews = reviews
        tours.append(tour)
    return tours

  def _insert_panoramas(self, conn: sqlite3.Connection, tour: Tour) -> None:
    for idx, pano in enumerate(tour.panoramas, start=1):
      file_url = (
          pano.file_url
          if pano.file_url
          else f"storage/panoramas/{tour.id}_pano_{idx}.jpg"
      )
      pano.file_url = file_url
      primary = pano.markers[0] if pano.markers else None
      cursor = conn.execute(
          """
          INSERT INTO panoramas (
              tour_id, title, marker_text, has_audio, file_url,
              marker_yaw, marker_pitch
          ) VALUES (?, ?, ?, ?, ?, ?, ?)
          """,
          (
              tour.id,
              pano.title,
              primary.text if primary else "",
              int(pano.has_audio),
              file_url,
              primary.yaw if primary else 0.0,
              primary.pitch if primary else 0.15,
          ),
      )
      pano.id = cursor.lastrowid
      for marker in pano.markers:
        marker_cursor = conn.execute(
            """
            INSERT INTO markers (
                panorama_id, marker_text, marker_yaw, marker_pitch
            ) VALUES (?, ?, ?, ?)
            """,
            (pano.id, marker.text, marker.yaw, marker.pitch),
        )
        marker.id = marker_cursor.lastrowid

  def save(self, tour: Tour) -> None:
    with self.db.get_connection() as conn:
      conn.execute(
          "INSERT OR IGNORE INTO users (id, role, password) VALUES (?, ?, ?)",
          (tour.author.id, "Гид", "123456"),
      )
      conn.execute(
          """
          INSERT INTO tours (
              id, title, description, status, category, country,
              city, price, submitted_date, moderation_comment, author_id
          ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
          """,
          (
              tour.id,
              tour.title,
              tour.description,
              tour.status,
              tour.category,
              tour.country,
              tour.city,
              tour.price,
              tour.submitted_date,
              tour.moderation_comment,
              tour.author.id,
          ),
      )
      self._insert_panoramas(conn, tour)

  def update(self, tour: Tour, sync_panoramas: bool = False) -> None:
    with self.db.get_connection() as conn:
      conn.execute(
          """
          UPDATE tours
          SET title = ?, description = ?, status = ?, category = ?,
              country = ?, city = ?, price = ?, submitted_date = ?,
              moderation_comment = ?
          WHERE id = ?
          """,
          (
              tour.title,
              tour.description,
              tour.status,
              tour.category,
              tour.country,
              tour.city,
              tour.price,
              tour.submitted_date,
              tour.moderation_comment,
              tour.id,
          ),
      )
      if sync_panoramas:
        conn.execute("DELETE FROM panoramas WHERE tour_id = ?", (tour.id,))
        self._insert_panoramas(conn, tour)

  def add_review(self, tour_id: str, review: Review) -> None:
    with self.db.get_connection() as conn:
      conn.execute(
          "INSERT OR IGNORE INTO users (id, role, password) VALUES (?, ?, ?)",
          (review.author.id, "Путешественник", "123456"),
      )
      conn.execute(
          """
          INSERT INTO reviews (tour_id, author_id, rating, text)
          VALUES (?, ?, ?, ?)
          """,
          (tour_id, review.author.id, review.rating, review.text),
      )

  def delete(self, tour_id: str) -> None:
    with self.db.get_connection() as conn:
      conn.execute("DELETE FROM tours WHERE id = ?", (tour_id,))
