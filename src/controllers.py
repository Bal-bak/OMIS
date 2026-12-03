from datetime import datetime

from model import Guide, Moderator, Panorama, Review, Tour, Traveler, User
from repository import TourRepositoryInterface, UserRepositoryInterface


class AuthController:

  def __init__(self, user_repo: UserRepositoryInterface):
    self.user_repo = user_repo
    self.current_user: User | None = None

  def register(
      self, email: str, password: str, role: str
  ) -> tuple[bool, str, User | None]:
    clean_email = email.strip().lower()
    clean_pass = password.strip()

    if not clean_email or "@" not in clean_email:
      return False, "Введите корректный Email.", None
    if len(clean_pass) < 4:
      return False, "Пароль должен содержать минимум 4 символа.", None
    if role not in ("Путешественник", "Гид"):
      return (
          False,
          "Самостоятельная регистрация доступна только для Путешественника и Гида.",
          None,
      )
    if self.user_repo.get_by_id(clean_email):
      return False, "Пользователь с таким Email уже зарегистрирован.", None

    user = (
        Guide(clean_email, clean_pass)
        if role == "Гид"
        else Traveler(clean_email, clean_pass)
    )
    self.user_repo.save(user)
    self.current_user = user
    return True, f"Учётная запись {user.id} ({user.role}) создана!", user

  def login(self, email: str, password: str) -> tuple[bool, str, User | None]:
    clean_email = email.strip().lower()
    clean_pass = password.strip()

    if not clean_email or not clean_pass:
      return False, "Заполните Email и пароль.", None

    user = self.user_repo.get_by_id(clean_email)
    if not user:
      return (
          False,
          "Пользователь с таким Email не найден. Пройдите регистрацию.",
          None,
      )
    if user.password != clean_pass:
      return False, "Неверный пароль.", None

    self.current_user = user
    return True, "Успешный вход", user


class TourController:

  def __init__(self, tour_repo: TourRepositoryInterface):
    self.tour_repo = tour_repo

  @property
  def tours(self) -> list[Tour]:
    return self.tour_repo.get_all()

  def create_tour(
      self,
      title: str,
      description: str,
      author: Guide,
      category: str,
      country: str,
      city: str,
      price: str,
      panoramas: list[Panorama],
  ) -> Tour:
    existing = self.tours
    numbers = [
        int(t.id[1:])
        for t in existing
        if t.id.startswith("t") and t.id[1:].isdigit()
    ]
    new_tour = Tour(
        f"t{max(numbers, default=0) + 1}",
        title,
        description,
        author,
        status="ON_MODERATION",
        category=category,
        country=country,
        city=city,
        price=price,
        panoramas=panoramas if panoramas else None,
    )
    self.tour_repo.save(new_tour)
    return new_tour

  def search_tours(
      self,
      query: str = "",
      country: str = "",
      city: str = "",
      categories: list[str] | None = None,
  ) -> list[Tour]:
    result = [t for t in self.tours if t.status == "PUBLISHED"]
    if query.strip():
      q = query.strip().lower()
      result = [
          t
          for t in result
          if q in t.title.lower() or q in t.description.lower()
      ]
    if country.strip():
      c = country.strip().lower()
      result = [t for t in result if c in t.country.lower()]
    if city.strip():
      ct = city.strip().lower()
      result = [t for t in result if ct in t.city.lower()]
    if categories:
      result = [t for t in result if t.category in categories]
    return result

  def publish_tour(self, tour: Tour) -> None:
    tour.status = "PUBLISHED"
    tour.moderation_comment = ""
    self.tour_repo.update(tour)

  def persist_edits(self, tour: Tour) -> None:
    """Сохраняет поля тура и текущий набор панорам без смены статуса."""
    self.tour_repo.update(tour, sync_panoramas=True)

  def update_tour(self, tour: Tour) -> None:
    """Сохраняет доработку и повторно отправляет тур на модерацию."""
    tour.status = "ON_MODERATION"
    tour.moderation_comment = ""
    tour.submitted_date = datetime.now().strftime("%d.%m.%Y")
    self.tour_repo.update(tour, sync_panoramas=True)


class ModerationController:

  def __init__(self, tour_controller: TourController):
    self.tour_controller = tour_controller

  def review_tour(
      self,
      tour: Tour,
      approved: bool,
      comments: str = "",
      criteria_checked: bool = True,
  ) -> tuple[bool, str]:
    if approved:
      if not criteria_checked:
        return (
            False,
            "Невозможно опубликовать тур: отметьте все 3 критерия проверки качества!",
        )
      self.tour_controller.publish_tour(tour)
      return True, f"Тур «{tour.title}» одобрен и опубликован в каталоге."
    else:
      tour.status = "NEEDS_REVISION"
      tour.moderation_comment = (
          comments.strip() or "Требуется доработка панорам и описания."
      )
      self.tour_controller.tour_repo.update(tour)
      return True, f"Тур «{tour.title}» возвращён гиду на доработку."


class ReviewController:

  def __init__(self, tour_repo: TourRepositoryInterface):
    self.tour_repo = tour_repo

  def add_review(
      self, tour: Tour, author: Traveler, rating: int, text: str = ""
  ) -> Review:
    review = Review(author, rating, text)
    tour.reviews.append(review)
    self.tour_repo.add_review(tour.id, review)
    return review


class PlayerController:

  def __init__(self):
    self.active_tour: Tour | None = None
    self.current_pano_index: int = 0

  def start_tour(self, tour: Tour) -> Tour:
    self.active_tour = tour
    self.current_pano_index = 0
    return tour

  def get_current_panorama(self) -> Panorama | None:
    if not self.active_tour or not self.active_tour.panoramas:
      return None
    return self.active_tour.panoramas[self.current_pano_index]

  def next_panorama(self) -> Panorama | None:
    if not self.active_tour or not self.active_tour.panoramas:
      return None
    self.current_pano_index = (self.current_pano_index + 1) % len(
        self.active_tour.panoramas
    )
    return self.get_current_panorama()
